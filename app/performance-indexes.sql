CREATE INDEX idx_appointments_professional_schedule ON appointments(professional_id,starts_at DESC,id DESC);
CREATE INDEX idx_appointments_patient_professional ON appointments(patient_id,professional_id);
CREATE INDEX idx_appointments_start ON appointments(starts_at,id);
