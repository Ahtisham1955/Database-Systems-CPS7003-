"""Execute the saved JOIN query and print an administrative summary."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.database import DEFAULT_DATABASE
from app.repositories import AppointmentRepository, DatabaseOperationError


def main():
    parser = argparse.ArgumentParser(description="Show the synthetic appointment JOIN example.")
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    args = parser.parse_args()
    try:
        rows = AppointmentRepository(args.database).list_summaries()
    except (OSError, DatabaseOperationError) as error:
        parser.exit(1, f"Query failed: {error}\n")
    print("ID | Patient | Professional | Service | Starts at | Status | Outcome")
    for row in rows:
        print(" | ".join(str(value) for value in row.values()))
    print(f"Rows: {len(rows)}")


if __name__ == "__main__":
    main()
