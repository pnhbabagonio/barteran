"""Regenerate database_seed.sql from the current development database.

Usage:  python scripts/dump_seed.py
"""

import os
import subprocess
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

OUTPUT = ROOT / "database_seed.sql"

env = os.environ
cmd = [
    "pg_dump",
    "--data-only",
    "--inserts",
    "--no-owner",
    "--no-privileges",
    f"--dbname=postgresql://{env['DB_USER']}:{env['DB_PASSWORD']}"
    f"@{env.get('DB_HOST', '127.0.0.1')}:{env.get('DB_PORT', '5432')}/{env['DB_NAME']}",
]

print("Running pg_dump...")
result = subprocess.run(cmd, capture_output=True, text=True)
if result.returncode != 0:
    print("pg_dump failed:", result.stderr, file=sys.stderr)
    sys.exit(1)

OUTPUT.write_text(result.stdout, encoding="utf-8")
size_mb = OUTPUT.stat().st_size / (1024 * 1024)
print(f"Wrote {OUTPUT} ({size_mb:.2f} MB)")
if size_mb > 10:
    print("WARNING: seed is larger than 10 MB.")
