CREATE TABLE auth_sessions (
 token_hash TEXT PRIMARY KEY,
 user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 expires_at INTEGER NOT NULL
);
CREATE TABLE login_attempts (
 attempt_key TEXT PRIMARY KEY,
 failures INTEGER NOT NULL CHECK(failures>=0),
 window_started INTEGER NOT NULL
);
PRAGMA user_version=2;
