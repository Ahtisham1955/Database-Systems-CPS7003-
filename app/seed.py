"""Deterministic, synthetic fixtures; no usable login credentials."""
from contextlib import closing

from app.database import DEFAULT_DATABASE, connect_database

STAMP = "2026-12-02 09:00:00"
# User accounts are inactive with intentionally unusable password sentinels.
# Account activation and real password hashing belong to the security phase.
SEED_DATA = {
    "patients": [
        dict(id=1, first_name="Ali", last_name="Example", date_of_birth="2000-03-15", phone="DEMO-001", email="ali@example.invalid", registered_at=STAMP, is_active=1),
        dict(id=2, first_name="Sana", last_name="Example", date_of_birth="1995-08-20", phone="DEMO-002", email="sana@example.invalid", registered_at="2026-11-30 08:00:00", is_active=1),
        dict(id=3, first_name="Bilal", last_name="Example", date_of_birth="1988-01-12", phone="DEMO-003", email=None, registered_at=STAMP, is_active=1),
    ],
    "professionals": [
        dict(id=10, first_name="Sara", last_name="Example", role="doctor", specialism="General Practice", is_active=1),
        dict(id=11, first_name="Omar", last_name="Example", role="nurse", specialism="Routine Observations", is_active=1),
    ],
    "services": [
        dict(id=1, name="General Check-up", description="Synthetic demonstration service", duration_minutes=20, is_active=1),
        dict(id=2, name="Routine Observations", description="Synthetic demonstration service", duration_minutes=15, is_active=1),
    ],
    "professional_services": [
        dict(professional_id=10, service_id=1, is_active=1),
        dict(professional_id=10, service_id=2, is_active=1),
        dict(professional_id=11, service_id=2, is_active=1),
    ],
    "users": [
        dict(id=1, username="demo_admin", password_hash="!disabled-demo-account!", role="admin", professional_id=None, is_active=0),
        dict(id=2, username="demo_reception", password_hash="!disabled-demo-account!", role="receptionist", professional_id=None, is_active=0),
        dict(id=3, username="demo_sara", password_hash="!disabled-demo-account!", role="clinician", professional_id=10, is_active=0),
        dict(id=4, username="demo_omar", password_hash="!disabled-demo-account!", role="clinician", professional_id=11, is_active=0),
    ],
    "appointments": [
        dict(id=101, patient_id=1, professional_id=10, service_id=1, starts_at="2026-12-08 10:00:00", ends_at="2026-12-08 10:20:00", status="booked", created_by_user_id=2, created_at=STAMP, updated_at=STAMP),
        dict(id=102, patient_id=2, professional_id=11, service_id=2, starts_at="2026-12-01 11:00:00", ends_at="2026-12-01 11:15:00", status="completed", created_by_user_id=2, created_at="2026-11-30 09:00:00", updated_at="2026-12-01 11:15:00"),
        dict(id=103, patient_id=3, professional_id=10, service_id=1, starts_at="2026-12-09 12:00:00", ends_at="2026-12-09 12:20:00", status="cancelled", created_by_user_id=2, created_at=STAMP, updated_at=STAMP),
    ],
    "appointment_records": [
        dict(id=1, appointment_id=102, outcome="Demo visit completed", administrative_notes="Synthetic training record only", follow_up_date="2026-12-15", recorded_by_user_id=4, created_at="2026-12-01 11:15:00", updated_at="2026-12-01 11:15:00"),
    ],
}


def seed_database(path=DEFAULT_DATABASE):
    """Insert exact fixtures or leave matching rows unchanged, in one transaction.

    Conflicting IDs or natural unique keys abort the entire transaction. Never
    overwrite user edits. This is a development fixture loader, not application CRUD.
    Identifiers come exclusively from the static SEED_DATA definitions above.
    """
    counts = {"inserted": 0, "unchanged": 0}
    with closing(connect_database(path)) as db:
        with db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("PRAGMA user_version").fetchone()[0] not in (1,2):
                raise ValueError("Seed data requires schema version 1 or 2")
            for table, records in SEED_DATA.items():
                for record in records:
                    keys = ("professional_id", "service_id") if table == "professional_services" else ("id",)
                    where = " AND ".join(f"{key}=?" for key in keys)
                    existing = db.execute(f"SELECT * FROM {table} WHERE {where}", tuple(record[key] for key in keys)).fetchone()
                    if existing is not None:
                        if dict(existing) != record:
                            raise ValueError(f"Conflicting sample row in {table}; no seed changes saved")
                        counts["unchanged"] += 1
                        continue
                    columns = ",".join(record)
                    placeholders = ",".join("?" for _ in record)
                    db.execute(f"INSERT INTO {table} ({columns}) VALUES ({placeholders})", tuple(record.values()))
                    counts["inserted"] += 1
    return counts
