"""Validated booking lifecycle. All persisted scheduling timestamps are UTC."""
from datetime import datetime, timedelta, timezone

from app.database import DEFAULT_DATABASE
from app.repositories.booking import booking_transaction
from app.repositories.records import RecordNotFound, positive_id

FORMAT = "%Y-%m-%d %H:%M:%S"


class BookingValidationError(ValueError):
    pass


class BookingConflict(BookingValidationError):
    pass


class BookingPermissionError(PermissionError):
    pass


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def timestamp(value):
    if not isinstance(value, str):
        raise BookingValidationError("Use YYYY-MM-DD HH:MM:SS in UTC")
    try:
        parsed = datetime.strptime(value, FORMAT)
    except ValueError as error:
        raise BookingValidationError("Invalid appointment date/time") from error
    if parsed.strftime(FORMAT) != value:
        raise BookingValidationError("Use YYYY-MM-DD HH:MM:SS in UTC")
    return parsed


def text(value, label, limit, optional=False):
    if value is None and optional:
        return None
    if not isinstance(value,str):
        raise BookingValidationError(f"{label} must be text")
    value=value.strip()
    if not value and optional:
        return None
    if not value or len(value)>limit:
        raise BookingValidationError(f"{label} must contain 1 to {limit} characters")
    return value


class BookingService:
    def __init__(self, database=DEFAULT_DATABASE, *, clock=utc_now):
        self.database=database
        self.clock=clock

    def _actor(self, repo, actor_id, allowed):
        positive_id(actor_id)
        user=repo.user(actor_id)
        if user is None or not user['is_active'] or user['role'] not in allowed:
            raise BookingPermissionError("An active authorised account is required")
        return user

    def _booked(self, repo, appointment_id):
        positive_id(appointment_id)
        row=repo.appointment(appointment_id)
        if row is None:
            raise RecordNotFound("Appointment not found")
        if row['status'] != 'booked':
            raise BookingValidationError("Only booked appointments can be changed")
        return row

    def _slot(self, repo, patient_id, professional_id, service_id, starts_at, now, exclude_id=0):
        for value in (patient_id,professional_id,service_id):
            positive_id(value)
        start=timestamp(starts_at)
        if start<=now:
            raise BookingValidationError("New appointment time must be in the future")
        eligible=repo.eligible_slot(patient_id,professional_id,service_id)
        if eligible is None:
            raise BookingValidationError("Patient, professional, service and pairing must exist and be active")
        try:
            end=start+timedelta(minutes=eligible['duration_minutes'])
        except OverflowError as error:
            raise BookingValidationError("Appointment interval is out of range") from error
        end_text=end.strftime(FORMAT)
        if repo.overlaps(patient_id,professional_id,starts_at,end_text,exclude_id):
            raise BookingConflict("Patient or professional already has an overlapping appointment")
        return starts_at,end_text

    def book(self, *, actor_id, patient_id, professional_id, service_id, starts_at):
        with booking_transaction(self.database) as repo:
            self._actor(repo,actor_id,{'admin','receptionist'})
            now=self.clock()
            start,end=self._slot(repo,patient_id,professional_id,service_id,starts_at,now)
            return repo.insert_appointment(patient_id,professional_id,service_id,start,end,actor_id,now.strftime(FORMAT))

    def reschedule(self, appointment_id, *, actor_id, starts_at, professional_id=None, service_id=None):
        with booking_transaction(self.database) as repo:
            self._actor(repo,actor_id,{'admin','receptionist'})
            row=self._booked(repo,appointment_id)
            professional_id=row['professional_id'] if professional_id is None else professional_id
            service_id=row['service_id'] if service_id is None else service_id
            now=self.clock()
            start,end=self._slot(repo,row['patient_id'],professional_id,service_id,starts_at,now,appointment_id)
            return repo.reschedule(appointment_id,professional_id,service_id,start,end,now.strftime(FORMAT))

    def cancel(self, appointment_id, *, actor_id):
        with booking_transaction(self.database) as repo:
            self._actor(repo,actor_id,{'admin','receptionist'})
            self._booked(repo,appointment_id)
            return repo.set_status(appointment_id,'cancelled',self.clock().strftime(FORMAT))

    def complete(self, appointment_id, *, actor_id, outcome, administrative_notes=None, follow_up_date=None):
        outcome=text(outcome,'Outcome',2000)
        notes=text(administrative_notes,'Administrative notes',5000,optional=True)
        with booking_transaction(self.database) as repo:
            actor=self._actor(repo,actor_id,{'clinician'})
            row=self._booked(repo,appointment_id)
            if actor['professional_id'] != row['professional_id'] or not repo.professional_active(row['professional_id']):
                raise BookingPermissionError("Only the assigned active clinician may complete this appointment")
            now=self.clock()
            if timestamp(row['ends_at'])>now:
                raise BookingValidationError("Appointment cannot be completed before its end time")
            if follow_up_date is not None:
                if not isinstance(follow_up_date,str):
                    raise BookingValidationError("Follow-up must be YYYY-MM-DD")
                try:
                    follow=datetime.strptime(follow_up_date,'%Y-%m-%d').date()
                except ValueError as error:
                    raise BookingValidationError("Invalid follow-up date") from error
                if follow.isoformat()!=follow_up_date or follow<timestamp(row['starts_at']).date():
                    raise BookingValidationError("Follow-up must be on or after the appointment date")
            stamp=now.strftime(FORMAT)
            result=repo.set_status(appointment_id,'completed',stamp)
            # Both writes commit together; any outcome failure rolls back the status.
            repo.insert_outcome(appointment_id,outcome,notes,follow_up_date,actor_id,stamp)
            return result
