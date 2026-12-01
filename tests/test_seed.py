"""Exercise fixture idempotency, rollback and real JOIN results."""
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest

from app.database import PROJECT_ROOT, connect_database, initialize_database
from app.seed import SEED_DATA, seed_database


class SeedTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "seed.sqlite3"
        initialize_database(self.path)

    def test_seed_is_idempotent_and_preserves_join_rows(self):
        total = sum(map(len, SEED_DATA.values()))
        self.assertEqual(seed_database(self.path), {"inserted": total, "unchanged": 0})
        self.assertEqual(seed_database(self.path), {"inserted": 0, "unchanged": total})
        with closing(connect_database(self.path)) as db:
            for table, rows in SEED_DATA.items():
                self.assertEqual(db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0], len(rows))
            rows = db.execute((PROJECT_ROOT / "queries/appointment_summary.sql").read_text()).fetchall()
            self.assertEqual([r['appointment_id'] for r in rows], [102, 101, 103])
            self.assertEqual(rows[1]['patient'], 'Ali Example')
            self.assertEqual(rows[1]['professional'], 'Sara Example')
            self.assertEqual(rows[1]['service'], 'General Check-up')
            self.assertEqual(rows[1]['outcome'], 'No outcome recorded')
            self.assertEqual(rows[0]['outcome'], 'Demo visit completed')
            self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(), [])
            self.assertEqual(db.execute('SELECT COUNT(*) FROM users WHERE is_active=1').fetchone()[0], 0)

    def test_conflicting_id_rolls_back_earlier_inserts(self):
        with closing(connect_database(self.path)) as db, db:
            db.execute("INSERT INTO services(id,name,duration_minutes) VALUES (1,'Existing service',30)")
        with self.assertRaisesRegex(ValueError, 'Conflicting'):
            seed_database(self.path)
        with closing(connect_database(self.path)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM patients').fetchone()[0], 0)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM professionals').fetchone()[0], 0)
            self.assertEqual(db.execute('SELECT name FROM services').fetchone()[0], 'Existing service')

    def test_unique_name_conflict_rolls_back(self):
        with closing(connect_database(self.path)) as db, db:
            db.execute("INSERT INTO services(id,name,duration_minutes) VALUES (99,'GENERAL CHECK-UP',30)")
        with self.assertRaises(sqlite3.IntegrityError):
            seed_database(self.path)
        with closing(connect_database(self.path)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM patients').fetchone()[0], 0)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM services').fetchone()[0], 1)

    def test_wrong_schema_refused_before_inserts(self):
        with closing(connect_database(self.path)) as db:
            db.execute('PRAGMA user_version=99')
        with self.assertRaisesRegex(ValueError, 'version 1 or 2'):
            seed_database(self.path)
        with closing(connect_database(self.path)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM patients').fetchone()[0], 0)

    def test_modified_seed_row_is_not_overwritten(self):
        seed_database(self.path)
        with closing(connect_database(self.path)) as db, db:
            db.execute("UPDATE patients SET phone='EDITED-DEMO' WHERE id=1")
        with self.assertRaises(ValueError):
            seed_database(self.path)
        with closing(connect_database(self.path)) as db:
            self.assertEqual(db.execute('SELECT phone FROM patients WHERE id=1').fetchone()[0], 'EDITED-DEMO')
