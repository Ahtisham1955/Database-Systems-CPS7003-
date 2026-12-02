"""Explicit, transactional installation of measured performance indexes."""
from app.database import DEFAULT_DATABASE,PROJECT_ROOT
from app.repositories.records import database_session


def normalize(sql):
    return ''.join(sql.rstrip(';').split()).lower()


def install_indexes(database=DEFAULT_DATABASE):
    statements=[part.strip() for part in (PROJECT_ROOT/'app/performance-indexes.sql').read_text().split(';') if part.strip()]
    installed=0
    with database_session(database) as db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute('PRAGMA user_version').fetchone()[0] not in (1,2):
            raise ValueError('Unsupported schema version for performance indexes')
        for statement in statements:
            name=statement.split()[2]
            existing=db.execute("SELECT sql FROM sqlite_master WHERE type='index' AND name=?",(name,)).fetchone()
            if existing:
                if normalize(existing[0])!=normalize(statement):
                    raise ValueError(f'Conflicting index definition: {name}')
                continue
            db.execute(statement)
            installed+=1
        db.execute('ANALYZE appointments')
    return installed
