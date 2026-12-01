"""SQL operations sharing one write transaction for a booking workflow."""
from contextlib import contextmanager

from app.repositories.records import database_session


class BookingRepository:
    def __init__(self, connection):
        self.db = connection

    def user(self, user_id):
        return self.db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()

    def appointment(self, appointment_id):
        return self.db.execute("SELECT * FROM appointments WHERE id=?", (appointment_id,)).fetchone()

    def eligible_slot(self, patient_id, professional_id, service_id):
        return self.db.execute("""SELECT s.duration_minutes FROM patients p
            JOIN professionals hp ON hp.id=?
            JOIN professional_services ps ON ps.professional_id=hp.id AND ps.service_id=?
            JOIN services s ON s.id=ps.service_id
            WHERE p.id=? AND p.is_active=1 AND hp.is_active=1
            AND s.is_active=1 AND ps.is_active=1""", (professional_id,service_id,patient_id)).fetchone()

    def professional_active(self, professional_id):
        row = self.db.execute("SELECT is_active FROM professionals WHERE id=?", (professional_id,)).fetchone()
        return row is not None and row['is_active'] == 1

    def overlaps(self, patient_id, professional_id, start, end, exclude_id=0):
        return self.db.execute("""SELECT id FROM appointments
            WHERE status != 'cancelled' AND id != ?
            AND (patient_id=? OR professional_id=?)
            AND starts_at < ? AND ends_at > ? LIMIT 1""",
            (exclude_id,patient_id,professional_id,end,start)).fetchone() is not None

    def insert_appointment(self, patient_id, professional_id, service_id, start, end, actor_id, stamp):
        cursor=self.db.execute("""INSERT INTO appointments
            (patient_id,professional_id,service_id,starts_at,ends_at,status,created_by_user_id,created_at,updated_at)
            VALUES (?,?,?,?,?,'booked',?,?,?)""",(patient_id,professional_id,service_id,start,end,actor_id,stamp,stamp))
        return dict(self.appointment(cursor.lastrowid))

    def reschedule(self, appointment_id, professional_id, service_id, start, end, stamp):
        self.db.execute("""UPDATE appointments SET professional_id=?,service_id=?,starts_at=?,ends_at=?,updated_at=? WHERE id=?""",
            (professional_id,service_id,start,end,stamp,appointment_id))
        return dict(self.appointment(appointment_id))

    def set_status(self, appointment_id, status, stamp):
        self.db.execute("UPDATE appointments SET status=?,updated_at=? WHERE id=?",(status,stamp,appointment_id))
        return dict(self.appointment(appointment_id))

    def insert_outcome(self, appointment_id, outcome, notes, follow_up, actor_id, stamp):
        self.db.execute("""INSERT INTO appointment_records
            (appointment_id,outcome,administrative_notes,follow_up_date,recorded_by_user_id,created_at,updated_at)
            VALUES (?,?,?,?,?,?,?)""",(appointment_id,outcome,notes,follow_up,actor_id,stamp,stamp))


@contextmanager
def booking_transaction(database):
    with database_session(database) as connection:
        # Reserve the SQLite write lock BEFORE checking availability.
        connection.execute("BEGIN IMMEDIATE")
        yield BookingRepository(connection)
