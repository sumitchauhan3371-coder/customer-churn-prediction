"""Rebuild the data audit, model, offline dashboard and SQL database."""
from pathlib import Path
import hashlib
import json
import sqlite3

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from score import probability, risk_band
from build import build

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "outputs"
SEED = 3371
COLUMNS = ["failed_calls", "complaint", "tenure_months", "charge_band",
           "call_seconds", "calls", "sms", "distinct_numbers", "age_group",
           "plan_code", "status", "age", "value_index", "churn"]
BOUNDS = [[0, 36], [0, 1], [3, 47], [0, 10], [0, 17090], [0, 255],
          [0, 522], [0, 97], [1, 2]]


def save(name, obj, pretty=False):
    opts = {"indent": 2} if pretty else {"separators": (",", ":")}
    (OUT / name).write_text(json.dumps(obj, allow_nan=False, **opts) + "\n", encoding="utf8")


def prepare(db):
    raw = (ROOT / "data/churn.csv").read_bytes()
    digest = hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()
    if digest != "72a4a660cba4166bab4f0c24e930d5453d1917e208c9ce2ed16b841347350dd3":
        raise ValueError("Unexpected input file. Check data/README.md before rebuilding.")
    d = pd.read_csv(ROOT / "data/churn.csv")
    d.columns = COLUMNS
    if d.isna().any().any() or set(d.churn) != {0, 1}:
        raise ValueError("Bad source data")
    audit = {"rows": len(d), "positives": int(d.churn.sum()),
             "duplicates": int(d.duplicated().sum()), "missing": int(d.isna().sum().sum()),
             "charge_10": int((d.charge_band == 10).sum()),
             "count_conflicts": int((d.distinct_numbers > d.calls).sum())}
    d.insert(0, "customer_id", [f"C{i+1:04}" for i in range(len(d))])
    d.to_sql("observations", db, index=False, if_exists="replace")
    db.executescript((ROOT / "sql/features.sql").read_text(encoding="utf8"))
    features = pd.read_sql("SELECT * FROM features ORDER BY customer_id", db, index_col="customer_id")
    assert features.index.tolist() == d.customer_id.tolist()
    groups = features.groupby(list(features), sort=True).ngroup().to_numpy()
    audit["profiles"] = len(np.unique(groups))
    y = d.churn.to_numpy()
    outer = StratifiedGroupKFold(5, shuffle=True, random_state=SEED)
    train, test = next(outer.split(features, y, groups))
    assert not (set(groups[train]) & set(groups[test]))
    d["profile_group"] = groups
    d["split"] = "train"
    d.loc[test, "split"] = "test"
    db.execute("DROP VIEW features")
    d.to_sql("observations", db, index=False, if_exists="replace")
    db.executescript((ROOT / "sql/features.sql").read_text(encoding="utf8"))
    return features, y, groups, train, test, audit


def metrics(y, p):
    return {"roc_auc": round(float(roc_auc_score(y, p)), 6),
            "average_precision": round(float(average_precision_score(y, p)), 6),
            "brier": round(float(brier_score_loss(y, p)), 6)}


def fit(x, y, groups):
    cv = StratifiedGroupKFold(5, shuffle=True, random_state=SEED+1)
    folds = list(cv.split(x, y, groups))
    for a, b in folds:
        assert not (set(groups[a]) & set(groups[b]))
    models = {
        "Logistic regression": make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)),
        "Boosted trees": GradientBoostingClassifier(n_estimators=150, max_depth=3,
                          learning_rate=0.06, min_samples_leaf=10, random_state=SEED)
    }
    # Fixed model specification. The logistic baseline never sees the outer holdout.
    validation, out_of_fold = {}, {}
    for name, estimator in models.items():
        logits = cross_val_predict(clone(estimator), x, y, cv=folds, method="decision_function")
        out_of_fold[name] = logits
        validation[name] = metrics(y, 1 / (1 + np.exp(-logits)))
    # Fit a sigmoid only on out-of-fold scores of the training population.
    calibration = LogisticRegression(C=1e5).fit(out_of_fold["Boosted trees"][:, None], y)
    final = models["Boosted trees"].fit(x, y)
    return final, calibration, validation, models["Logistic regression"].fit(x, y)


def portable(model, calibration, names):
    slope = float(calibration.coef_[0, 0])
    prior = model.init_.class_prior_[1]
    base = float(calibration.intercept_[0] + slope * np.log(prior / (1 - prior)))

    def branch(tree, i=0):
        if tree.children_left[i] == -1:
            return float(tree.value[i, 0, 0] * model.learning_rate * slope)
        return [int(tree.feature[i]), float(tree.threshold[i]),
                branch(tree, tree.children_left[i]), branch(tree, tree.children_right[i])]

    return {"fields": list(names), "bounds": BOUNDS, "intercept": base,
            "trees": [branch(t.tree_) for t in model.estimators_[:, 0]]}


def group_interval(y, p, groups):
    # Bootstrap by unique profile, carrying all rows with that profile together.
    rng = np.random.default_rng(SEED)
    lookup = [np.flatnonzero(groups == key) for key in np.unique(groups)]
    auc = []
    for _ in range(500):
        idx = np.concatenate([lookup[i] for i in rng.integers(len(lookup), size=len(lookup))])
        if len(np.unique(y[idx])) == 2:
            auc.append(roc_auc_score(y[idx], p[idx]))
    return np.quantile(auc, [0.025, 0.975]).round(4).tolist()


def run():
    OUT.mkdir(exist_ok=True)
    db = sqlite3.connect(":memory:")
    frame, y, groups, train, test, audit = prepare(db)
    x = frame.to_numpy()
    model, correction, scores, simple = fit(x[train], y[train], groups[train])
    artifact = portable(model, correction, frame.columns)
    actual = correction.predict_proba(model.decision_function(x)[:, None])[:, 1]
    check = np.array([probability(artifact, values) for values in x.tolist()])
    np.testing.assert_allclose(actual, check, atol=1e-12, rtol=0)
    targets, prob = y[test], check[test]
    result = {"audit": audit, "seed": SEED, "train": len(train), "test": len(test),
              "positives": int(targets.sum()), "train_positives": int(y[train].sum()),
              "test_profiles": int(len(np.unique(groups[test]))),
              "validation": scores, "test_metrics": {
                  "Constant baseline": metrics(targets, np.full(len(test), y[train].mean())),
                  "Logistic regression": metrics(targets, simple.predict_proba(x[test])[:, 1]),
                  "Calibrated trees": metrics(targets, prob)},
              "auc_interval": group_interval(targets, prob, groups[test])}
    held = frame.iloc[test].reset_index()
    held["probability"] = prob
    held["risk_band"] = [risk_band(p) for p in prob]
    held["churn"] = targets
    held = held.sort_values(["probability", "customer_id"], ascending=[False, True])
    held.to_sql("holdout", db, index=False, if_exists="replace")
    held.to_csv(OUT / "holdout.csv", index=False, lineterminator="\n")
    top = int(held.head(100).churn.sum())
    result["top_100_captured"] = top
    result["top_100_lift"] = round((top/100) / targets.mean(), 3)
    save("model.json", artifact)
    save("metrics.json", result, True)
    print(json.dumps(result, indent=2))
    with sqlite3.connect(OUT / "churn.sqlite") as dest:
        db.backup(dest)
    db.close()
    build()


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        run()
