SELECT s.id AS service_id,s.name AS service,COUNT(a.id) AS appointments,
 COUNT(CASE WHEN a.status='completed' THEN 1 END) AS completed,
 COUNT(CASE WHEN a.status='cancelled' THEN 1 END) AS cancelled,
 COALESCE(ROUND(SUM(CASE WHEN a.status!='cancelled' THEN (julianday(a.ends_at)-julianday(a.starts_at))*1440 END),2),0) AS non_cancelled_minutes,
 ROUND(AVG(CASE WHEN a.status!='cancelled' THEN (julianday(a.ends_at)-julianday(a.starts_at))*1440 END),2) AS avg_minutes,
 MIN(a.starts_at) AS first_scheduled_at,MAX(a.starts_at) AS last_scheduled_at
FROM services s LEFT JOIN scoped a ON a.service_id=s.id
GROUP BY s.id,s.name
HAVING COUNT(a.id)>=:min_count
ORDER BY appointments DESC,s.name COLLATE NOCASE,s.id;
