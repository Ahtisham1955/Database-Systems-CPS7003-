"""Parameterised database operations; no UI or scheduling logic lives here."""
from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3

from app.database import DEFAULT_DATABASE, PROJECT_ROOT, connect_database


class RecordNotFound(LookupError):
    """The requested record does not exist."""


class DatabaseOperationError(RuntimeError):
    """Database operation failed; original exception is retained as its cause."""


class DataIntegrityError(DatabaseOperationError):
    """A database constraint rejected an operation."""


@contextmanager
def database_session(path):
    try:
        with closing(connect_database(path)) as db:
            with db:
                yield db
    except sqlite3.IntegrityError as error:
        raise DataIntegrityError("Record violates a database constraint") from error
    except sqlite3.Error as error:
        raise DatabaseOperationError("Database operation failed") from error


def positive_id(record_id):
    if type(record_id) is not int or record_id <= 0:
        raise ValueError("Record ID must be a positive integer")


class _RecordRepository:
    # SQL identifiers are fixed by the concrete classes, never request data.
    TABLE = None
    FIELDS = frozenset()
    REQUIRED = frozenset()
    IMMUTABLE = frozenset()

    def __init__(self, database=DEFAULT_DATABASE):
        self.database = Path(database)

    def _validate_fields(self, fields, creating=False):
        unknown = set(fields) - self.FIELDS
        if unknown:
            raise ValueError("Unknown or protected fields: " + ", ".join(sorted(unknown)))
        if creating:
            missing = self.REQUIRED - set(fields)
            if missing:
                raise ValueError("Missing required fields: " + ", ".join(sorted(missing)))
        elif set(fields) & self.IMMUTABLE:
            raise ValueError("Creation metadata cannot be updated")
        if not fields:
            raise ValueError("At least one field is required")

    def create(self, **fields):
        self._validate_fields(fields, creating=True)
        columns = ", ".join(fields)
        placeholders = ", ".join("?" for _ in fields)
        with database_session(self.database) as db:
            cursor = db.execute(f"INSERT INTO {self.TABLE} ({columns}) VALUES ({placeholders})", tuple(fields.values()))
            row = db.execute(f"SELECT * FROM {self.TABLE} WHERE id=?", (cursor.lastrowid,)).fetchone()
            return dict(row)

    def get(self, record_id):
        positive_id(record_id)
        with database_session(self.database) as db:
            row = db.execute(f"SELECT * FROM {self.TABLE} WHERE id=?", (record_id,)).fetchone()
            return dict(row) if row is not None else None

    def list_all(self, *, limit=100, offset=0):
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError("Limit must be an integer between 1 and 1000")
        if type(offset) is not int or offset < 0:
            raise ValueError("Offset must be a non-negative integer")
        with database_session(self.database) as db:
            return [dict(row) for row in db.execute(f"SELECT * FROM {self.TABLE} ORDER BY id LIMIT ? OFFSET ?", (limit, offset))]

    def update(self, record_id, **fields):
        positive_id(record_id)
        self._validate_fields(fields)
        assignments = ", ".join(f"{column}=?" for column in fields)
        with database_session(self.database) as db:
            cursor = db.execute(f"UPDATE {self.TABLE} SET {assignments} WHERE id=?", (*fields.values(), record_id))
            if cursor.rowcount == 0:
                raise RecordNotFound(f"No {self.TABLE} record with ID {record_id}")
            return dict(db.execute(f"SELECT * FROM {self.TABLE} WHERE id=?", (record_id,)).fetchone())

    def delete(self, record_id):
        """Delete an unreferenced record; FK restrictions preserve linked history."""
        positive_id(record_id)
        with database_session(self.database) as db:
            if db.execute(f"DELETE FROM {self.TABLE} WHERE id=?", (record_id,)).rowcount == 0:
                raise RecordNotFound(f"No {self.TABLE} record with ID {record_id}")


class PatientRepository(_RecordRepository):
    TABLE = "patients"
    FIELDS = frozenset({"first_name", "last_name", "date_of_birth", "phone", "email", "registered_at", "is_active"})
    REQUIRED = frozenset({"first_name", "last_name", "date_of_birth", "phone", "registered_at"})
    IMMUTABLE = frozenset({"registered_at"})


class ProfessionalRepository(_RecordRepository):
    TABLE = "professionals"
    FIELDS = frozenset({"first_name", "last_name", "role", "specialism", "is_active"})
    REQUIRED = frozenset({"first_name", "last_name", "role"})


class ServiceRepository(_RecordRepository):
    TABLE = "services"
    FIELDS = frozenset({"name", "description", "duration_minutes", "is_active"})
    REQUIRED = frozenset({"name", "duration_minutes"})


class AppointmentRepository:
    """Read-only appointment summaries until booking services enforce rules."""
    def __init__(self, database=DEFAULT_DATABASE):
        self.database = Path(database)

    def list_summaries(self):
        sql = (PROJECT_ROOT / "queries" / "appointment_summary.sql").read_text(encoding="utf-8")
        with database_session(self.database) as db:
            return [dict(row) for row in db.execute(sql)]

    def list_for_user(self, user):
        with database_session(self.database) as db:
            where=' WHERE a.professional_id=?' if user['role']=='clinician' else ''
            args=(user['professional_id'],) if where else ()
            rows=db.execute('SELECT a.id,a.patient_id,a.professional_id,a.service_id,a.starts_at,a.ends_at,a.status FROM appointments a'+where+' ORDER BY a.starts_at,a.id',args).fetchall()
            return [dict(row) for row in rows]
