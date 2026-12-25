"""Rank historical accounts, evaluate the shortlist and price a hypothetical campaign."""
import csv
import io
import json
import math
from pathlib import Path

import pandas as pd
from score import probability, risk_band

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "outputs"


def load():
    frame = pd.read_csv(OUT / "holdout.csv", float_precision="round_trip")
    model, metrics = (json.loads((OUT / f"{name}.json").read_text()) for name in ("model", "metrics"))
    if frame.customer_id.duplicated().any() or len(frame) != metrics["test"]:
        raise ValueError("Holdout IDs or record count do not match the model report")
    return rank(frame), model, metrics


def rank(frame):
    ordered = frame.sort_values(["probability", "customer_id"], ascending=[False, True]).reset_index(drop=True)
    return ordered.assign(priority=ordered.index + 1)


def campaign(ranked, limit, cost=10, value=500, success=10):
    if not isinstance(limit, int) or not 1 <= limit <= len(ranked):
        raise ValueError("Contact limit must be within the cohort")
    if not all(math.isfinite(v) and v >= 0 for v in (cost, value, success)) or success > 100:
        raise ValueError("Invalid cost, value or success rate")
    positive = int(ranked.churn.sum())
    captured = int(ranked.iloc[:limit].churn.sum())
    random = limit * positive / len(ranked)
    # This is retrospective scenario arithmetic, never an observed treatment effect.
    spend = cost * limit
    return dict(found=captured, missed=positive - captured, precision=captured / limit,
                recall=captured / positive if positive else None, random=random,
                lift=captured / random if random else None, spend=spend,
                net=captured * success / 100 * value - spend,
                break_even=spend / (captured * value) if captured * value else None)


def score_upload(raw, model):
    if len(raw) > 2_000_000:
        raise ValueError("Upload a CSV smaller than 2 MB")
    stream = io.StringIO(raw.decode("utf-8-sig"), newline="")
    reader = csv.DictReader(stream, strict=True)
    if reader.fieldnames != model["fields"]:
        raise ValueError("Use the nine columns in the same order as the example")
    rows = []
    for i, record in enumerate(reader, 2):
        if len(rows) >= 10_000:
            raise ValueError("A maximum of 10,000 profiles can be scored at once")
        try:
            if None in record:
                raise ValueError("Unexpected extra column")
            p = probability(model, [int(record[k]) for k in model["fields"]])
        except (TypeError, ValueError) as error:
            raise ValueError(f"Check row {i} for missing, extra or out-of-range values") from error
        rows.append((i, p, risk_band(p)))
    if not rows:
        raise ValueError("The file has no profiles")
    return pd.DataFrame(rows, columns=["source_line", "probability", "risk_band"])


def calibration(frame):
    groups = frame.groupby(pd.cut(frame.probability, [0, .2, .4, .6, .8, 1],
                                  include_lowest=True, labels=False), observed=True)
    bands = groups.agg(Accounts=("churn", "size"), Predicted=("probability", "mean"),
                       Observed=("churn", "mean")).reset_index(drop=True)
    bands["Difference"] = bands.Observed - bands.Predicted
    return bands
