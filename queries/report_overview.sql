SELECT COUNT(*) AS appointments,
 COUNT(DISTINCT patient_id) AS distinct_patients,
 COALESCE(SUM(CASE WHEN status='booked' THEN 1 ELSE 0 END),0) AS booked,
 COALESCE(SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END),0) AS completed,
 COALESCE(SUM(CASE WHEN status='cancelled' THEN 1 ELSE 0 END),0) AS cancelled,
 ROUND(100.0*SUM(CASE WHEN status='cancelled' THEN 1 ELSE 0 END)/NULLIF(COUNT(*),0),2) AS cancellation_percent,
 ROUND(AVG(CASE WHEN status!='cancelled' THEN (julianday(ends_at)-julianday(starts_at))*1440 END),2) AS avg_non_cancelled_minutes
FROM scoped;
