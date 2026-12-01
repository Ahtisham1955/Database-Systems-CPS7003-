"""Execute the saved JOIN query and print an administrative summary."""
import argparse
from contextlib import closing
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.database import DEFAULT_DATABASE, connect_database


def main():
    parser = argparse.ArgumentParser(description="Show the synthetic appointment JOIN example.")
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    args = parser.parse_args()
    try:
        sql = (ROOT / "queries" / "appointment_summary.sql").read_text(encoding="utf-8")
        with closing(connect_database(args.database)) as db:
            rows = db.execute(sql).fetchall()
    except (OSError, sqlite3.Error) as error:
        parser.exit(1, f"Query failed: {error}\n")
    print("ID | Patient | Professional | Service | Starts at | Status | Outcome")
    for row in rows:
        print(" | ".join(str(value) for value in row))
    print(f"Rows: {len(rows)}")


if __name__ == "__main__":
    main()
