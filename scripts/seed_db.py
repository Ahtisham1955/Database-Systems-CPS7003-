"""Load synthetic development data; never overwrite conflicting records."""
import argparse
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.database import DEFAULT_DATABASE
from app.seed import seed_database


def main():
    parser = argparse.ArgumentParser(description="Insert synthetic sample data into an existing schema-v1 database.")
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    args = parser.parse_args()
    try:
        result = seed_database(args.database)
    except (OSError, sqlite3.Error, ValueError) as error:
        parser.exit(1, f"Seeding failed; no seed changes saved: {error}\n")
    print(f"Synthetic seed: {result['inserted']} inserted, {result['unchanged']} unchanged.")
    print("Demo accounts are inactive and cannot be used to log in.")


if __name__ == "__main__":
    main()
