SELECT strftime('%Y-%m',starts_at) AS month,COUNT(*) AS appointments,
 SUM(CASE WHEN status='cancelled' THEN 1 ELSE 0 END) AS cancelled,
 ROUND(100.0*SUM(CASE WHEN status='cancelled' THEN 1 ELSE 0 END)/COUNT(*),2) AS cancellation_percent
FROM scoped GROUP BY strftime('%Y-%m',starts_at) ORDER BY month;
