-- Each appointment has exactly one patient, professional and service.
-- LEFT JOIN keeps appointments without an outcome in the result.
SELECT
    a.id AS appointment_id,
    p.first_name || ' ' || p.last_name AS patient,
    hp.first_name || ' ' || hp.last_name AS professional,
    s.name AS service,
    a.starts_at,
    a.status,
    COALESCE(ar.outcome, 'No outcome recorded') AS outcome
FROM appointments AS a
JOIN patients AS p ON p.id = a.patient_id
JOIN professionals AS hp ON hp.id = a.professional_id
JOIN services AS s ON s.id = a.service_id
LEFT JOIN appointment_records AS ar ON ar.appointment_id = a.id
ORDER BY a.starts_at, a.id;
