"""Pack the dashboard for file://, static hosting or a local web server."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def build():
    src, out = ROOT / "src", ROOT / "outputs"
    def load(name):
        return json.loads((out / name).read_text(encoding="utf-8"))
    model = load("model.json")
    with (out / "holdout.csv").open(encoding="utf-8", newline="") as f:
        rows = [[r["customer_id"], [int(r[k]) for k in model["fields"]],
                 float(r["probability"]), int(r["churn"])] for r in csv.DictReader(f)]
    payload = json.dumps({"model": model, "metrics": load("metrics.json"), "rows": rows},
                         separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    html = (src / "template.html").read_text(encoding="utf-8")
    for key, path in [("STYLES", "style.css"), ("ENGINE", "engine.js"), ("APP", "app.js")]:
        html = html.replace("{{" + key + "}}", (src / path).read_text(encoding="utf-8"))
    html = html.replace("{{DATA}}", payload)
    (ROOT / "index.html").write_bytes(html.encode("utf-8"))


if __name__ == "__main__":
    build()
