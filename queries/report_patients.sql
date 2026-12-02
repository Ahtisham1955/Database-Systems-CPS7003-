SELECT p.id AS patient_id,p.first_name||' '||p.last_name AS patient,
 COUNT(a.id) AS appointments,COUNT(CASE WHEN a.status='completed' THEN 1 END) AS completed,
 MAX(CASE WHEN a.status='completed' THEN a.starts_at END) AS last_completed_at,
 MIN(CASE WHEN a.status='booked' AND a.starts_at>=:as_of THEN a.starts_at END) AS next_booked_at
FROM patients p JOIN scoped a ON a.patient_id=p.id
GROUP BY p.id,p.first_name,p.last_name
ORDER BY appointments DESC,patient COLLATE NOCASE,p.id;
