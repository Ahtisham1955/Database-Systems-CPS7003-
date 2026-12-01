"""Run from any working directory: python scripts/init_db.py."""
import argparse
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.database import DEFAULT_DATABASE, initialize_database


def main():
    parser = argparse.ArgumentParser(description="Create a new Riverside SQLite database without overwriting existing data.")
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    args = parser.parse_args()
    try:
        path = initialize_database(args.database)
    except FileExistsError:
        parser.exit(1, "Database already exists; no changes made. Use a new path for a fresh database.\n")
    except (OSError, sqlite3.Error) as error:
        parser.exit(1, f"Database creation failed: {error}\n")
    print(f"Created schema version 1 with 7 empty tables: {path}")


if __name__ == "__main__":
    main()
