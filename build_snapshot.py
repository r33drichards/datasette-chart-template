"""Build a read-only Datasette database and hashed chart assets from public CSV."""
import argparse
import csv
from datetime import date
from hashlib import sha256
from html import escape
import json
from math import isfinite
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parent

def build(source, root):
    rows = []
    with source.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != ["series", "date", "value"]:
            raise ValueError("Expected CSV columns: series,date,value")
        for row in reader:
            series = row["series"].strip()
            day = date.fromisoformat(row["date"]).isoformat()
            number = float(row["value"])
            if not series or not isfinite(number):
                raise ValueError(f"Missing series or non-finite value on row {reader.line_num}")
            rows.append((series, day, number))
    rows.sort()
    if not rows or len({(series, day) for series, day, _ in rows}) != len(rows):
        raise ValueError("Need at least one row and unique (series, date) pairs")

    assets = root / "src/chart-data"
    assets.mkdir(parents=True, exist_ok=True)
    groups = {}
    for series, day, value in rows:
        groups.setdefault(series, []).append([day, value])
    options = []
    for series, points in groups.items():
        body = json.dumps({"series": series, "points": points}, separators=(",", ":"),
                          ensure_ascii=False, allow_nan=False).encode("utf-8")
        digest = sha256(body).hexdigest()
        (assets / f"{digest}.json").write_bytes(body)
        # This file is a Jinja include. Keep user-supplied braces literal as well as HTML-safe.
        label = escape(series).replace("{", "&#123;").replace("}", "&#125;")
        options.append(f'<option value="{digest}">{label}</option>')

    db = root / "build/observations.db"
    db.parent.mkdir(parents=True, exist_ok=True)
    tmp = db.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    try:
        with sqlite3.connect(tmp) as conn:
            conn.execute("""CREATE TABLE observations (
                series TEXT NOT NULL, date TEXT NOT NULL, value REAL NOT NULL,
                PRIMARY KEY (series, date))""")
            conn.executemany("INSERT INTO observations VALUES (?, ?, ?)", rows)
        tmp.replace(db)
    finally:
        tmp.unlink(missing_ok=True)

    include = root / "src/templates/_chart_series.html"
    include.parent.mkdir(parents=True, exist_ok=True)
    include.write_text("\n".join(options) + "\n", encoding="utf-8")
    return db

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="?", type=Path, default=ROOT / "examples/observations.csv")
    args = parser.parse_args()
    print(build(args.csv, ROOT).relative_to(ROOT))
