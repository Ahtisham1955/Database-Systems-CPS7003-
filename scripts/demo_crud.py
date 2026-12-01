"""Demonstrate repository CRUD in a disposable database, not the local fixtures."""
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.database import initialize_database
from app.repositories import PatientRepository, ProfessionalRepository, ServiceRepository


def main():
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "crud-demo.sqlite3"
        initialize_database(path)
        examples = [
            (PatientRepository, dict(first_name="Demo", last_name="Patient", date_of_birth="2000-01-01", phone="DEMO-CRUD", registered_at="2026-12-02 09:00:00"), dict(phone="DEMO-UPDATED")),
            (ProfessionalRepository, dict(first_name="Demo", last_name="Professional", role="doctor"), dict(specialism="General Practice")),
            (ServiceRepository, dict(name="Demo Service", duration_minutes=20), dict(duration_minutes=30)),
        ]
        for repo_class, fields, changes in examples:
            repo = repo_class(path)
            created = repo.create(**fields)
            record_id = created['id']
            print(f"{repo_class.__name__}: CREATE id={record_id}")
            print(f"  READ: {repo.get(record_id)}")
            print(f"  UPDATE: {repo.update(record_id, **changes)}")
            repo.delete(record_id)
            print(f"  DELETE: remaining={len(repo.list_all())}; get={repo.get(record_id)}")
    print("Temporary demo removed; local seed data unchanged.")


if __name__ == "__main__":
    main()
