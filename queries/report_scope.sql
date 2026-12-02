-- Shared bound parameters: start/end are UTC timestamps; end is exclusive.
WITH scoped AS (
 SELECT * FROM appointments
 WHERE (:start IS NULL OR starts_at >= :start)
   AND (:end IS NULL OR starts_at < :end)
)
