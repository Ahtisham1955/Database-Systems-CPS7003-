"""Database access API for clinic records."""
from .records import (
    PatientRepository, ProfessionalRepository, ServiceRepository,
    AppointmentRepository, RecordNotFound, DataIntegrityError, DatabaseOperationError,
)
