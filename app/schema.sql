-- Schema version 1. Business-layer rules are documented separately.
CREATE TABLE patients (
 id INTEGER PRIMARY KEY,
 first_name TEXT NOT NULL CHECK(length(trim(first_name)) > 0),
 last_name TEXT NOT NULL CHECK(length(trim(last_name)) > 0),
 date_of_birth TEXT NOT NULL,
 phone TEXT NOT NULL CHECK(length(trim(phone)) > 0),
 email TEXT,
 registered_at TEXT NOT NULL,
 is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1))
);
CREATE TABLE professionals (
 id INTEGER PRIMARY KEY,
 first_name TEXT NOT NULL CHECK(length(trim(first_name)) > 0),
 last_name TEXT NOT NULL CHECK(length(trim(last_name)) > 0),
 role TEXT NOT NULL CHECK(length(trim(role)) > 0),
 specialism TEXT,
 is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1))
);
CREATE TABLE services (
 id INTEGER PRIMARY KEY,
 name TEXT NOT NULL COLLATE NOCASE UNIQUE CHECK(length(trim(name)) > 0),
 description TEXT,
 duration_minutes INTEGER NOT NULL CHECK(typeof(duration_minutes) = 'integer' AND duration_minutes > 0),
 is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1))
);
CREATE TABLE professional_services (
 professional_id INTEGER NOT NULL,
 service_id INTEGER NOT NULL,
 is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)),
 PRIMARY KEY(professional_id,service_id),
 FOREIGN KEY(professional_id) REFERENCES professionals(id) ON DELETE RESTRICT ON UPDATE RESTRICT,
 FOREIGN KEY(service_id) REFERENCES services(id) ON DELETE RESTRICT ON UPDATE RESTRICT
);
CREATE TABLE users (
 id INTEGER PRIMARY KEY,
 username TEXT NOT NULL COLLATE NOCASE UNIQUE CHECK(length(trim(username)) > 0),
 password_hash TEXT NOT NULL CHECK(length(trim(password_hash)) > 0),
 role TEXT NOT NULL CHECK(role IN ('admin','receptionist','clinician')),
 professional_id INTEGER UNIQUE,
 is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)),
 CHECK(role != 'clinician' OR professional_id IS NOT NULL),
 FOREIGN KEY(professional_id) REFERENCES professionals(id) ON DELETE RESTRICT ON UPDATE RESTRICT
);
CREATE TABLE appointments (
 id INTEGER PRIMARY KEY,
 patient_id INTEGER NOT NULL,
 professional_id INTEGER NOT NULL,
 service_id INTEGER NOT NULL,
 starts_at TEXT NOT NULL,
 ends_at TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'booked' CHECK(status IN ('booked','completed','cancelled')),
 created_by_user_id INTEGER NOT NULL,
 created_at TEXT NOT NULL,
 updated_at TEXT NOT NULL,
 CHECK(ends_at > starts_at),
 FOREIGN KEY(patient_id) REFERENCES patients(id) ON DELETE RESTRICT ON UPDATE RESTRICT,
 FOREIGN KEY(professional_id,service_id) REFERENCES professional_services(professional_id,service_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
 FOREIGN KEY(created_by_user_id) REFERENCES users(id) ON DELETE RESTRICT ON UPDATE RESTRICT
);
CREATE TABLE appointment_records (
 id INTEGER PRIMARY KEY,
 appointment_id INTEGER NOT NULL UNIQUE,
 outcome TEXT NOT NULL CHECK(length(trim(outcome)) > 0),
 administrative_notes TEXT,
 follow_up_date TEXT,
 recorded_by_user_id INTEGER NOT NULL,
 created_at TEXT NOT NULL,
 updated_at TEXT NOT NULL,
 FOREIGN KEY(appointment_id) REFERENCES appointments(id) ON DELETE RESTRICT ON UPDATE RESTRICT,
 FOREIGN KEY(recorded_by_user_id) REFERENCES users(id) ON DELETE RESTRICT ON UPDATE RESTRICT
);
PRAGMA user_version = 1;
