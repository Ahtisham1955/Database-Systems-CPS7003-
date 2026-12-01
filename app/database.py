"""SQLite connections and create-only schema initialisation (standard library)."""
from pathlib import Path
import sqlite3

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATABASE = PROJECT_ROOT / "instance" / "riverside.sqlite3"
SCHEMA = Path(__file__).with_name("schema.sql")


def connect_database(path=DEFAULT_DATABASE):
    """Open an existing database with foreign keys enabled for this connection."""
    database_path = Path(path).resolve()
    connection = sqlite3.connect(database_path.as_uri() + "?mode=rw", uri=True, timeout=5)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    if connection.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
        connection.close()
        raise RuntimeError("SQLite foreign-key enforcement is unavailable")
    return connection


def initialize_database(path=DEFAULT_DATABASE):
    """Create a new schema atomically. Never overwrite an existing file."""
    database_path = Path(path).resolve()
    schema = SCHEMA.read_text(encoding="utf-8")
    database_path.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation protects existing files, including empty ones.
    with database_path.open("xb"):
        pass
    connection = None
    try:
        connection = connect_database(database_path)
        connection.executescript("BEGIN IMMEDIATE;\n" + schema + "\nCOMMIT;")
    except Exception:
        if connection is not None:
            connection.close()
            connection = None
        # This function created this exact file; no existing database is removed.
        database_path.unlink(missing_ok=True)
        raise
    finally:
        if connection is not None:
            connection.close()
    return database_path
