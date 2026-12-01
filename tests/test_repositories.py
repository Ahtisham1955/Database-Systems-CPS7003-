"""Repository integration checks against real, isolated SQLite databases."""
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest

from app.database import connect_database, initialize_database
from app.seed import seed_database
from app.repositories import (PatientRepository, ProfessionalRepository, ServiceRepository,
    AppointmentRepository, RecordNotFound, DataIntegrityError, DatabaseOperationError)


class RepositoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'repository.sqlite3'
        initialize_database(self.path)

    def patient(self, name='Demo'):
        return dict(first_name=name, last_name='Example', date_of_birth='2000-01-01', phone='DEMO', registered_at='2026-12-02 09:00:00')

    def test_crud_for_all_three_entities(self):
        examples = [(PatientRepository,self.patient(),dict(phone='UPDATED')),
            (ProfessionalRepository,dict(first_name='Sara',last_name='Example',role='doctor'),dict(specialism='General Practice')),
            (ServiceRepository,dict(name='Demo',duration_minutes=20),dict(duration_minutes=30))]
        for cls,fields,changes in examples:
            with self.subTest(entity=cls.__name__):
                repo=cls(self.path)
                row=repo.create(**fields)
                self.assertEqual(repo.get(row['id']), row)
                self.assertEqual(cls(self.path).list_all(), [row])
                updated=repo.update(row['id'], **changes)
                for key,value in changes.items():
                    self.assertEqual(updated[key], value)
                repo.delete(row['id'])
                self.assertIsNone(repo.get(row['id']))

    def test_constraint_failure_rolls_back_and_preserves_cause(self):
        repo=ServiceRepository(self.path)
        row=repo.create(name='Check-up',duration_minutes=20)
        with self.assertRaises(DataIntegrityError) as error:
            repo.update(row['id'],duration_minutes=-1)
        self.assertIsInstance(error.exception.__cause__,sqlite3.IntegrityError)
        self.assertEqual(repo.get(row['id'])['duration_minutes'],20)
        with self.assertRaises(DataIntegrityError):
            repo.create(name='CHECK-UP',duration_minutes=15)
        self.assertEqual(len(repo.list_all()),1)

    def test_referenced_patient_delete_restricted_but_deactivation_allowed(self):
        seed_database(self.path)
        repo=PatientRepository(self.path)
        with self.assertRaises(DataIntegrityError):
            repo.delete(1)
        self.assertEqual(repo.update(1,is_active=0)['is_active'],0)
        self.assertIsNotNone(repo.get(1))

    def test_unknown_fields_ids_and_creation_metadata_rejected(self):
        repo=PatientRepository(self.path)
        row=repo.create(**self.patient())
        for fields in ({'id':99},{'first_name = NULL; DROP TABLE patients; --':'x'},{}):
            with self.subTest(fields=fields),self.assertRaises(ValueError):
                repo.update(row['id'],**fields)
        with self.assertRaises(ValueError):
            repo.update(row['id'],registered_at='changed')
        with self.assertRaises(ValueError):
            repo.create(first_name='Incomplete')
        for bad_id in (True,0,-1,'1 OR 1=1'):
            with self.subTest(id=bad_id),self.assertRaises(ValueError):
                repo.get(bad_id)
        self.assertEqual(repo.get(row['id']),row)

    def test_sql_payload_is_stored_as_literal_data(self):
        repo=PatientRepository(self.path)
        payload="Robert'); DROP TABLE patients; --"
        row=repo.create(**self.patient(payload))
        self.assertEqual(repo.get(row['id'])['first_name'],payload)
        self.assertEqual(len(repo.list_all()),1)

    def test_missing_update_delete_and_database_errors(self):
        repo=PatientRepository(self.path)
        with self.assertRaises(RecordNotFound):
            repo.update(999,phone='DEMO')
        with self.assertRaises(RecordNotFound):
            repo.delete(999)
        with self.assertRaises(DatabaseOperationError):
            PatientRepository(self.path.with_name('missing.sqlite3')).list_all()

    def test_pagination_and_bounds(self):
        repo=PatientRepository(self.path)
        first=repo.create(**self.patient('First'))
        second=repo.create(**self.patient('Second'))
        self.assertEqual(repo.list_all(limit=1),[first])
        self.assertEqual(repo.list_all(limit=1,offset=1),[second])
        for kwargs in ({'limit':0},{'limit':True},{'offset':-1},{'limit':1001}):
            with self.subTest(kwargs=kwargs),self.assertRaises(ValueError):
                repo.list_all(**kwargs)

    def test_appointment_summary_uses_data_access_layer(self):
        seed_database(self.path)
        rows=AppointmentRepository(self.path).list_summaries()
        self.assertEqual([r['appointment_id'] for r in rows],[102,101,103])
        self.assertEqual(rows[1]['patient'],'Ali Example')
        self.assertEqual(rows[1]['outcome'],'No outcome recorded')
