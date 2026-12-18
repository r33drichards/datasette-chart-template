"""Start the public, read-only Datasette snapshot."""
from pathlib import Path
import sys
import os

from datasette.cli import cli

root = Path(os.environ["APP_ROOT"]) if "APP_ROOT" in os.environ else Path(__file__).resolve().parent.parent
src = root / "src"
db = root / "build/observations.db"
if not db.is_file():
    sys.exit("Run python build_snapshot.py first.")
cli(["serve", "-i", str(db), "--template-dir", str(src / "templates"),
     "--plugins-dir", str(src / "plugins"), "--static", f"chart-static:{src / 'static'}",
     "--setting", "default_cache_ttl", "0", *sys.argv[1:]])
