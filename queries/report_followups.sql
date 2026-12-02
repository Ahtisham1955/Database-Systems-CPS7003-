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
