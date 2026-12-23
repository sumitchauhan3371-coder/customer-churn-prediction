"""Batch churn scoring from the portable model, using only Python's standard library."""
import argparse
import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def risk_band(p):
    return "High" if p >= 0.50 else "Medium" if p >= 0.20 else "Low"


def probability(model, values):
    """Each internal node is [field, cutoff, left, right]. A number is a leaf."""
    if len(values) != len(model["fields"]):
        raise ValueError("Wrong number of predictors")
    for name, value, (lo, hi) in zip(model["fields"], values, model["bounds"]):
        if not isinstance(value, int) or not lo <= value <= hi:
            raise ValueError(f"{name} must be an integer from {lo} to {hi}")
    log_odds = model["intercept"]
    for tree in model["trees"]:
        node = tree
        while isinstance(node, list):
            field, threshold, left, right = node
            node = left if values[field] <= threshold else right
        log_odds += node
    return 1 / (1 + math.exp(-log_odds))


def batch(source, target):
    model = json.loads((ROOT / "outputs/model.json").read_text(encoding="utf-8"))
    results = []
    with source.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != model["fields"]:
            raise ValueError("Use the nine headers from data/example.csv in the same order")
        for line, row in enumerate(reader, 2):
            try:
                if None in row:
                    raise ValueError("Unexpected extra column")
                values = [int(row[k]) for k in model["fields"]]
                p = probability(model, values)
            except (ValueError, TypeError) as err:
                raise ValueError(f"Line {line}: {err}") from err
            results.append((line, f"{p:.8f}", risk_band(p)))
    if not results:
        raise ValueError("Input contains no records")
    with target.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["source_line", "probability", "risk_band"])
        writer.writerows(results)
    print(f"Scored {len(results)} profiles in {target}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    batch(args.source, args.output)
