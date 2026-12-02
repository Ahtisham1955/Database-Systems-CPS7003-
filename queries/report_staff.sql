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
