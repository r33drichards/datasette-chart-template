"""Exercise the actual Datasette HTTP app, including the chart and cache policy."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import json
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from build_snapshot import ROOT, build

@contextmanager
def process():
    with tempfile.TemporaryFile() as log:
        p = subprocess.Popen([sys.executable, "edge/serve.py", "--port", "0"], cwd=ROOT,
                             stdout=log, stderr=log)
        try:
            for _ in range(100):
                log.seek(0)
                output = log.read().decode()
                if p.poll() is not None:
                    raise AssertionError(output)
                if match := re.search(r"Uvicorn running on (http://127\.0\.0\.1:\d+)", output):
                    yield match[1]
                    return
                time.sleep(0.05)
            raise AssertionError("Server startup timed out: " + output)
        finally:
            p.terminate()
            p.wait(timeout=10)

class SnapshotTest(unittest.TestCase):
    def test_http(self):
        db = build(ROOT / "examples/observations.csv", ROOT)
        with sqlite3.connect(db) as conn:
            expected = conn.execute(
                "SELECT date, value FROM observations WHERE series='North' ORDER BY date"
            ).fetchall()

        with process() as base:
            with urlopen(base + "/chart") as page:
                html = page.read().decode()
                self.assertNotIn("immutable", page.headers.get("Cache-Control", ""))
            digest = re.search(r'<option value="([a-f0-9]{64})">North</option>', html)[1]
            with urlopen(base + "/chart-static/chart.js") as script:
                self.assertIn(b'credentials: "omit"', script.read())
            asset = base + f"/chart-data/{digest}.json"
            with urlopen(asset) as response:
                raw = response.read()
                self.assertEqual(response.headers["Cache-Control"], "public, max-age=31536000, immutable")
                self.assertEqual(int(response.headers["Content-Length"]), len(raw))
                self.assertEqual(sha256(raw).hexdigest(), digest)
                self.assertEqual(json.loads(raw), {"series": "North", "points": [list(r) for r in expected]})
            with urlopen(Request(asset, method="HEAD")) as response:
                self.assertEqual(int(response.headers["Content-Length"]), len(raw))
                self.assertEqual(response.read(), b"")
            for headers in ({"Cookie": "example=1"}, {"Authorization": "Bearer example"}, {"Range": "bytes=0-5"}):
                with urlopen(Request(asset, headers=headers)) as response:
                    self.assertEqual(response.headers["Cache-Control"], "private, no-store")
            with urlopen(asset + "?example=1") as response:
                self.assertEqual(response.headers["Cache-Control"], "private, no-store")
            with self.assertRaises(HTTPError) as missing:
                urlopen(base + "/chart-data/" + "0" * 64 + ".json")
            self.assertEqual(missing.exception.code, 404)
            missing.exception.close()

    def test_changed_content_gets_a_new_url_and_keeps_old_asset(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture = root / "public.csv"
            fixture.write_text("series,date,value\nNorth,2026-01-01,2\n")
            build(fixture, root)
            old, = (root / "src/chart-data").glob("*.json")
            fixture.write_text("series,date,value\nNorth,2026-01-01,3\n")
            build(fixture, root)
            self.assertEqual(len(list((root / "src/chart-data").glob("*.json"))), 2)
            self.assertNotIn(old.stem, (root / "src/templates/_chart_series.html").read_text())
            self.assertEqual(json.loads(old.read_bytes())["points"], [["2026-01-01", 2]])

if __name__ == "__main__":
    unittest.main()
