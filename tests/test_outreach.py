from unittest import TestCase

from src.dataset import DATA
from src.outreach import calibration, campaign, load, rank, score_upload
from src.score import probability, risk_band


class Outreach(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.model, _ = load()

    def test_all_contact_limits(self):
        found = 0
        for k, y in enumerate(self.rows.churn, 1):
            found += y
            stats = campaign(self.rows, k)
            self.assertEqual(found, stats["found"])
            self.assertEqual(stats["precision"], found/k)
            self.assertEqual(stats["recall"], found/99)
        self.assertEqual(stats["lift"], 1)

    def test_label_independence(self):
        other = self.rows.assign(churn=1-self.rows.churn).iloc[::-1]
        self.assertEqual(rank(other).customer_id.tolist(), self.rows.customer_id.tolist())

    def test_campaign(self):
        self.assertEqual(campaign(self.rows, 50)["found"], 49)
        scenario = campaign(self.rows, 100, 10, 500, 10)
        self.assertEqual(scenario["found"], 73)
        self.assertAlmostEqual(scenario["net"], 2650)
        self.assertAlmostEqual(scenario["break_even"], 1000/36500)
        self.assertIsNone(campaign(self.rows, 100, value=0)["break_even"])
        for k in (-1, 0, 630):
            with self.assertRaises(ValueError):
                campaign(self.rows, k)
        with self.assertRaises(ValueError):
            campaign(self.rows, 50, cost=float("nan"))

    def test_batch(self):
        sample = (DATA / "example.csv").read_bytes()
        self.assertEqual(score_upload(sample, self.model).risk_band.tolist(), ["High","Medium","Low"])
        for raw in [b"bad", sample.replace(b"7,1,7,", b"37,1,7,"), sample.replace(b"7,1,7,", b"7,,7,"),
                    sample.splitlines()[0], b"x"*2_000_001]:
            with self.assertRaises(ValueError):
                score_upload(raw, self.model)

    def test_bands_and_calibration(self):
        self.assertEqual([risk_band(p) for p in (0,.199,.2,.499,.5,1)],
                         ["Low","Low","Medium","Medium","High","High"])
        bands=calibration(self.rows)
        self.assertEqual(bands.Accounts.sum(),629)
        self.assertAlmostEqual(bands.Observed.dot(bands.Accounts),99)
        profile = self.rows.iloc[0][self.model["fields"]].astype(int).tolist()
        self.assertAlmostEqual(probability(self.model, profile), self.rows.iloc[0].probability)
        profile[1] = 0
        self.assertLess(probability(self.model,profile),.8)
