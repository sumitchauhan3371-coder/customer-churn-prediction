"""Check the shipped project from any folder with Python 3.10+."""
import csv
import json
import re
import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from score import batch, probability, risk_band

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "outputs"


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.metrics = json.loads((OUT / "metrics.json").read_text())
        cls.model = json.loads((OUT / "model.json").read_text())
        cls.db = sqlite3.connect((OUT / "churn.sqlite").as_uri() + "?mode=ro", uri=True)
        cls.db.row_factory = sqlite3.Row
        cls.rows = cls.db.execute("SELECT * FROM holdout ORDER BY probability DESC, customer_id").fetchall()

    @classmethod
    def tearDownClass(cls):
        cls.db.close()

    def test_integrity(self):
        self.assertEqual(self.db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        self.assertEqual(len(self.rows), self.metrics["test"])
        self.assertEqual(sum(r["churn"] for r in self.rows), self.metrics["positives"])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM observations").fetchone()[0], 3150)
        bad = """SELECT customer_id FROM holdout EXCEPT
                 SELECT customer_id FROM observations WHERE split='test'"""
        self.assertFalse(self.db.execute(bad).fetchall())

    def test_group_isolation(self):
        fields = self.model["fields"]
        self.assertEqual(len(fields), 9)
        self.assertFalse({"age", "age_group", "churn", "status", "value_index"} & set(fields))
        query = ("SELECT COUNT(*) FROM observations GROUP BY "+",".join(fields)
                 +" HAVING COUNT(DISTINCT split)>1")
        self.assertFalse(self.db.execute(query).fetchall())

    def test_queries(self):
        sql = (ROOT / "sql/analysis.sql").read_text(encoding="utf-8")
        tables = [self.db.execute(q).fetchall() for q in sql.split(";") if q.strip()]
        self.assertEqual(len(tables), 6)
        self.assertFalse(tables[1])
        self.assertEqual(tables[2][0]["captured"], self.metrics["top_100_captured"])
        self.assertEqual(tables[2][0]["lift"], round(self.metrics["top_100_lift"], 2))
        for idx in (3, 4):
            self.assertEqual(sum(row["accounts"] for row in tables[idx]), len(self.rows))

    def test_auc_and_brier(self):
        yes = [r["probability"] for r in self.rows if r["churn"]]
        no = [r["probability"] for r in self.rows if not r["churn"]]
        auc = sum((a > b) + .5*(a == b) for a in yes for b in no)/(len(yes)*len(no))
        brier = sum((r["probability"]-r["churn"])**2 for r in self.rows)/len(self.rows)
        stats = self.metrics["test_metrics"]["Calibrated trees"]
        self.assertAlmostEqual(stats["roc_auc"], auc, places=6)
        self.assertAlmostEqual(stats["brier"], brier, places=6)

    def test_sql_csv_dashboard_agree(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        data = json.loads(re.search(r'<script id="dataset" type="application/json">(.*?)</script>', html)[1])
        self.assertEqual(data["metrics"], self.metrics)
        self.assertEqual(data["model"], self.model)
        with (OUT / "holdout.csv").open(newline="") as f:
            csv_rows = list(csv.DictReader(f))
        self.assertEqual(len(self.rows), len(csv_rows))
        self.assertEqual(len(self.rows), len(data["rows"]))
        for r, record, displayed in zip(self.rows, csv_rows, data["rows"]):
            self.assertEqual({k: str(r[k]) for k in r.keys()}, record)
            values = [r[k] for k in self.model["fields"]]
            self.assertEqual(displayed, [r["customer_id"], values, r["probability"], r["churn"]])
            self.assertAlmostEqual(probability(self.model, values), r["probability"], places=12)
            self.assertEqual(risk_band(r["probability"]), r["risk_band"])

    def test_batch(self):
        with TemporaryDirectory() as d:
            output = Path(d) / "predictions.csv"
            source = ROOT / "data/example.csv"
            batch(source, output)
            with output.open(newline="") as f:
                self.assertEqual([r["risk_band"] for r in csv.DictReader(f)], ["High", "Medium", "Low"])
            with self.assertRaises(FileExistsError):
                batch(source, output)
            invalid = Path(d) / "invalid.csv"
            invalid.write_text(source.read_text().replace("7,1,7,", "37,1,7,"))
            with self.assertRaises(ValueError):
                batch(invalid, Path(d) / "bad.csv")
            self.assertFalse((Path(d) / "bad.csv").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
