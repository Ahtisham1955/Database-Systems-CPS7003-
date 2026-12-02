# Executable report SQL catalogue

Each report executes the shared scope followed by the corresponding fixed SQL file.

Bound values for the reproducible demo: start=NULL, end=NULL, min_count=0, as_of=2026-12-02 09:00:00 UTC.


## overview

```sql
-- Shared bound parameters: start/end are UTC timestamps; end is exclusive.
WITH scoped AS (
 SELECT * FROM appointments
 WHERE (:start IS NULL OR starts_at >= :start)
   AND (:end IS NULL OR starts_at < :end)
)
SELECT COUNT(*) AS appointments,
 COUNT(DISTINCT patient_id) AS distinct_patients,
 COALESCE(SUM(CASE WHEN status='booked' THEN 1 ELSE 0 END),0) AS booked,
 COALESCE(SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END),0) AS completed,
 COALESCE(SUM(CASE WHEN status='cancelled' THEN 1 ELSE 0 END),0) AS cancelled,
 ROUND(100.0*SUM(CASE WHEN status='cancelled' THEN 1 ELSE 0 END)/NULLIF(COUNT(*),0),2) AS cancellation_percent,
 ROUND(AVG(CASE WHEN status!='cancelled' THEN (julianday(ends_at)-julianday(starts_at))*1440 END),2) AS avg_non_cancelled_minutes
FROM scoped;
```


## services

```sql
-- Shared bound parameters: start/end are UTC timestamps; end is exclusive.
WITH scoped AS (
 SELECT * FROM appointments
 WHERE (:start IS NULL OR starts_at >= :start)
   AND (:end IS NULL OR starts_at < :end)
)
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
```


## staff

```sql
-- Shared bound parameters: start/end are UTC timestamps; end is exclusive.
WITH scoped AS (
 SELECT * FROM appointments
 WHERE (:start IS NULL OR starts_at >= :start)
   AND (:end IS NULL OR starts_at < :end)
)
-- Aggregate first, then rank: ties share rank; identifier makes display deterministic.
, workload AS (
 SELECT hp.id AS professional_id,hp.first_name||' '||hp.last_name AS professional,
 COUNT(a.id) AS appointments,
 COUNT(CASE WHEN a.status!='cancelled' THEN 1 END) AS non_cancelled,
 COALESCE(ROUND(SUM(CASE WHEN a.status!='cancelled' THEN (julianday(a.ends_at)-julianday(a.starts_at))*1440 END),2),0) AS non_cancelled_minutes
 FROM professionals hp LEFT JOIN scoped a ON a.professional_id=hp.id
 GROUP BY hp.id,hp.first_name,hp.last_name
)
SELECT DENSE_RANK() OVER (ORDER BY non_cancelled DESC) AS workload_rank,*
FROM workload ORDER BY workload_rank,professional COLLATE NOCASE,professional_id;
```


## cancellations

```sql
-- Shared bound parameters: start/end are UTC timestamps; end is exclusive.
WITH scoped AS (
 SELECT * FROM appointments
 WHERE (:start IS NULL OR starts_at >= :start)
   AND (:end IS NULL OR starts_at < :end)
)
SELECT strftime('%Y-%m',starts_at) AS month,COUNT(*) AS appointments,
 SUM(CASE WHEN status='cancelled' THEN 1 ELSE 0 END) AS cancelled,
 ROUND(100.0*SUM(CASE WHEN status='cancelled' THEN 1 ELSE 0 END)/COUNT(*),2) AS cancellation_percent
FROM scoped GROUP BY strftime('%Y-%m',starts_at) ORDER BY month;
```


## patients

```sql
-- Shared bound parameters: start/end are UTC timestamps; end is exclusive.
WITH scoped AS (
 SELECT * FROM appointments
 WHERE (:start IS NULL OR starts_at >= :start)
   AND (:end IS NULL OR starts_at < :end)
)
SELECT p.id AS patient_id,p.first_name||' '||p.last_name AS patient,
 COUNT(a.id) AS appointments,COUNT(CASE WHEN a.status='completed' THEN 1 END) AS completed,
 MAX(CASE WHEN a.status='completed' THEN a.starts_at END) AS last_completed_at,
 MIN(CASE WHEN a.status='booked' AND a.starts_at>=:as_of THEN a.starts_at END) AS next_booked_at
FROM patients p JOIN scoped a ON a.patient_id=p.id
GROUP BY p.id,p.first_name,p.last_name
ORDER BY appointments DESC,patient COLLATE NOCASE,p.id;
```


## followups

```sql
-- Shared bound parameters: start/end are UTC timestamps; end is exclusive.
WITH scoped AS (
 SELECT * FROM appointments
 WHERE (:start IS NULL OR starts_at >= :start)
   AND (:end IS NULL OR starts_at < :end)
)
-- Correlated anti-query: a future booking on/after the follow-up date removes the candidate.
-- Unlike the other reports, the date window applies to follow_up_date, not visit start.
SELECT a.id AS appointment_id,p.first_name||' '||p.last_name AS patient,
 hp.first_name||' '||hp.last_name AS professional,r.follow_up_date,
 CASE WHEN r.follow_up_date<substr(:as_of,1,10) THEN 'Past date' ELSE 'Upcoming' END AS follow_up_state
FROM appointment_records r JOIN appointments a ON a.id=r.appointment_id
JOIN patients p ON p.id=a.patient_id JOIN professionals hp ON hp.id=a.professional_id
WHERE a.status='completed' AND r.follow_up_date IS NOT NULL
 AND (:start IS NULL OR r.follow_up_date>=substr(:start,1,10))
 AND (:end IS NULL OR r.follow_up_date<substr(:end,1,10))
 AND NOT EXISTS (
  SELECT 1 FROM appointments future
  WHERE future.patient_id=a.patient_id AND future.status='booked'
   AND future.starts_at>=r.follow_up_date||' 00:00:00' AND future.starts_at>=:as_of
 )
ORDER BY r.follow_up_date,p.id,a.id;
```
