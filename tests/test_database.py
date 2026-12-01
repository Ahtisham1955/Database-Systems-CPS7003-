"""Constraint tests use disposable databases and synthetic fixtures only."""
from pathlib import Path
import sqlite3
import tempfile
import unittest

from app.database import connect_database, initialize_database

STAMP = "2026-12-08 09:00:00"


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "test.sqlite3"
        initialize_database(self.path)
        self.db = connect_database(self.path)
        self.addCleanup(self.db.close)
        self.db.execute("INSERT INTO patients VALUES (1,'Ali','Example','2000-03-15','dummy',NULL,?,1)", (STAMP,))
        self.db.execute("INSERT INTO professionals VALUES (10,'Sara','Example','doctor',NULL,1)")
        self.db.execute("INSERT INTO services VALUES (2,'Check-up',NULL,20,1)")
        self.db.execute("INSERT INTO professional_services VALUES (10,2,1)")
        # Dummy sentinel hash for constraints only; this is not a usable login account.
        self.db.execute("INSERT INTO users VALUES (5,'reception','test-only-hash','receptionist',NULL,1)")
        self.db.execute("INSERT INTO users VALUES (6,'clinician','test-only-hash','clinician',10,1)")
        self.db.commit()

    def appointment(self, patient=1, service=2, end="2026-12-08 10:20:00", status="booked"):
        self.db.execute("INSERT INTO appointments VALUES (101,?,10,?,'2026-12-08 10:00:00',?,?,5,?,?)", (patient,service,end,status,STAMP,STAMP))

    def test_schema_and_connections(self):
        tables = {r[0] for r in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertEqual(tables, {'patients','professionals','services','professional_services','users','appointments','appointment_records'})
        self.assertEqual(self.db.execute("PRAGMA user_version").fetchone()[0], 1)
        other = connect_database(self.path)
        try:
            self.assertEqual(other.execute("PRAGMA foreign_keys").fetchone()[0], 1)
        finally:
            other.close()

    def test_valid_linked_records_and_persistence(self):
        self.appointment(status="completed")
        self.db.execute("INSERT INTO appointment_records VALUES (1,101,'Completed',NULL,NULL,6,?,?)", (STAMP,STAMP))
        self.db.commit()
        other = connect_database(self.path)
        try:
            row = other.execute("SELECT p.first_name, s.name, r.outcome FROM appointments a JOIN patients p ON p.id=a.patient_id JOIN services s ON s.id=a.service_id JOIN appointment_records r ON r.appointment_id=a.id").fetchone()
            self.assertEqual(tuple(row), ('Ali','Check-up','Completed'))
            self.assertEqual(other.execute("PRAGMA integrity_check").fetchone()[0], 'ok')
            self.assertEqual(other.execute("PRAGMA foreign_key_check").fetchall(), [])
        finally:
            other.close()

    def test_missing_patient_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.appointment(patient=999)

    def test_unoffered_service_rejected(self):
        self.db.execute("INSERT INTO services VALUES (3,'Other',NULL,15,1)")
        with self.assertRaises(sqlite3.IntegrityError):
            self.appointment(service=3)

    def test_case_insensitive_unique_names(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO users(username,password_hash,role) VALUES ('RECEPTION','test-only','admin')")
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO services(name,duration_minutes) VALUES ('CHECK-UP',20)")

    def test_duration_and_active_constraints(self):
        for value in (0,-10,1.5):
            with self.subTest(duration=value), self.assertRaises(sqlite3.IntegrityError):
                self.db.execute("UPDATE services SET duration_minutes=? WHERE id=2", (value,))
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE patients SET is_active=2 WHERE id=1")

    def test_clinician_link_and_account_role(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO users(username,password_hash,role) VALUES ('unlinked','test-only','clinician')")
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE users SET role='unknown' WHERE id=5")
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO users(username,password_hash,role,professional_id) VALUES ('duplicate','test-only','clinician',10)")

    def test_invalid_interval_and_status(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.appointment(end='2026-12-08 10:00:00')
        with self.assertRaises(sqlite3.IntegrityError):
            self.appointment(status='unknown')

    def test_restrict_parent_delete_and_update(self):
        self.appointment()
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("DELETE FROM patients WHERE id=1")
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE professionals SET id=11 WHERE id=10")

    def test_one_outcome_per_appointment(self):
        self.appointment(status='completed')
        self.db.execute("INSERT INTO appointment_records VALUES (1,101,'Done',NULL,NULL,6,?,?)", (STAMP,STAMP))
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO appointment_records VALUES (2,101,'Duplicate',NULL,NULL,6,?,?)", (STAMP,STAMP))

    def test_required_fields_and_pair_uniqueness(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE patients SET first_name=' ' WHERE id=1")
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE patients SET phone=NULL WHERE id=1")
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO professional_services VALUES (10,2,1)")

    def test_reinitialisation_preserves_existing_data(self):
        before = self.path.read_bytes()
        with self.assertRaises(FileExistsError):
            initialize_database(self.path)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM patients').fetchone()[0], 1)

    def test_connection_does_not_create_missing_database(self):
        missing = self.path.with_name('missing.sqlite3')
        with self.assertRaises(sqlite3.OperationalError):
            connect_database(missing)
        self.assertFalse(missing.exists())


if __name__ == '__main__':
    unittest.main()
