"""Read the bundled study offline and regenerate its CSV exports on demand."""
import csv
from contextlib import closing
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
DATABASE = (DATA / "churn.sqlite").as_uri() + "?mode=ro"


def holdout():
    with closing(sqlite3.connect(DATABASE, uri=True)) as db:
        db.row_factory = sqlite3.Row
        query = "SELECT * FROM holdout ORDER BY probability DESC, customer_id"
        return [dict(row) for row in db.execute(query)]


def tables():
    yield "holdout", holdout()


def export(folder):
    folder.mkdir(parents=True, exist_ok=True)
    for name, rows in tables():
        with (folder / f"{name}.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    export(ROOT / "exports")
