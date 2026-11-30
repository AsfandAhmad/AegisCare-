"""SQLite data layer: connection handling, schema, constraints and seed data."""

import sqlite3
import tempfile
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import config
from .security import encrypt, hash_password

# Allowed values for logs.action, enforced by a CHECK constraint.
LOG_ACTIONS = (
    "login",
    "login_failed",
    "logout",
    "view",
    "add",
    "update",
    "anonymize",
    "decrypt",
    "export",
    "delete",
    "consent",
    "error",
)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _sql_list(values) -> str:
    return ", ".join(f"'{v}'" for v in values)


SCHEMA = f"""
CREATE TABLE IF NOT EXISTS users (
    user_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    username       TEXT    NOT NULL UNIQUE,
    password_hash  TEXT    NOT NULL,
    role           TEXT    NOT NULL CHECK (role IN ({_sql_list(config.ROLES)})),
    created_at     TEXT    NOT NULL
);

-- name / contact / diagnosis hold Fernet ciphertext (encrypted at rest).
-- anonymized_* stay NULL until an admin runs "Anonymize Data".
CREATE TABLE IF NOT EXISTS patients (
    patient_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name                TEXT    NOT NULL CHECK (length(name) > 0),
    contact             TEXT    NOT NULL CHECK (length(contact) > 0),
    diagnosis           TEXT    NOT NULL CHECK (length(diagnosis) > 0),
    anonymized_name     TEXT    UNIQUE,
    anonymized_contact  TEXT,
    date_added          TEXT    NOT NULL,
    updated_at          TEXT,
    created_by          INTEGER REFERENCES users(user_id),
    updated_by          INTEGER REFERENCES users(user_id)
);

-- Append-only audit trail. Each row stores a SHA-256 hash chained to the
-- previous row so any tampering is detectable.
CREATE TABLE IF NOT EXISTS logs (
    log_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER REFERENCES users(user_id),
    role        TEXT,
    action      TEXT    NOT NULL CHECK (action IN ({_sql_list(LOG_ACTIONS)})),
    timestamp   TEXT    NOT NULL,
    details     TEXT,
    prev_hash   TEXT    NOT NULL,
    entry_hash  TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_logs_timestamp ON logs(timestamp);
CREATE INDEX IF NOT EXISTS idx_logs_user ON logs(user_id);

-- Record identity and provenance can never be rewritten.
CREATE TRIGGER IF NOT EXISTS patients_immutable_fields
BEFORE UPDATE OF patient_id, date_added, created_by ON patients
WHEN NEW.patient_id IS NOT OLD.patient_id
  OR NEW.date_added IS NOT OLD.date_added
  OR NEW.created_by IS NOT OLD.created_by
BEGIN
    SELECT RAISE(ABORT, 'patient_id, date_added and created_by are immutable');
END;

-- Once anonymized, a pseudonym cannot be removed or reassigned.
CREATE TRIGGER IF NOT EXISTS patients_pseudonym_immutable
BEFORE UPDATE OF anonymized_name ON patients
WHEN OLD.anonymized_name IS NOT NULL AND NEW.anonymized_name IS NOT OLD.anonymized_name
BEGIN
    SELECT RAISE(ABORT, 'anonymized_name cannot change once assigned');
END;

CREATE TRIGGER IF NOT EXISTS logs_no_update
BEFORE UPDATE ON logs
BEGIN
    SELECT RAISE(ABORT, 'Audit log is append-only: updates are not allowed');
END;

CREATE TRIGGER IF NOT EXISTS logs_no_delete
BEFORE DELETE ON logs
BEGIN
    SELECT RAISE(ABORT, 'Audit log is append-only: deletes are not allowed');
END;
"""

SEED_USERS = (
    ("admin", "admin123", "admin"),
    ("Dr. Bob", "doc123", "doctor"),
    ("Alice_recep", "rec123", "receptionist"),
)

# (name, contact, diagnosis, days_ago) - fictional demo data
SEED_PATIENTS = (
    ("John Carter", "0301-555-1234", "Hypertension", 12),
    ("Maria Lopez", "0322-555-8871", "Type 2 Diabetes", 40),
    ("Ahmed Raza", "0333-555-4592", "Asthma", 95),
    ("Emily Chen", "0345-555-2210", "Migraine", 200),
    ("Robert King", "0300-555-7765", "Fractured Wrist", 400),
)


def get_connection() -> sqlite3.Connection:
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(config.DB_PATH, timeout=config.DB_TIMEOUT)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def connect():
    """Yield a connection that commits on success and rolls back on error."""
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _seed(conn: sqlite3.Connection) -> None:
    if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        now = utc_now()
        conn.executemany(
            "INSERT INTO users (username, password_hash, role, created_at) VALUES (?, ?, ?, ?)",
            [(u, hash_password(p), r, now) for u, p, r in SEED_USERS],
        )

    if conn.execute("SELECT COUNT(*) FROM patients").fetchone()[0] == 0:
        admin_id = conn.execute(
            "SELECT user_id FROM users WHERE role = 'admin' ORDER BY user_id LIMIT 1"
        ).fetchone()[0]
        now = datetime.now(timezone.utc)
        rows = []
        for name, contact, diagnosis, days_ago in SEED_PATIENTS:
            added = (now - timedelta(days=days_ago)).isoformat(timespec="seconds")
            rows.append(
                (encrypt(name), encrypt(contact), encrypt(diagnosis), added, admin_id)
            )
        conn.executemany(
            "INSERT INTO patients (name, contact, diagnosis, date_added, created_by) "
            "VALUES (?, ?, ?, ?, ?)",
            rows,
        )


def init_db() -> None:
    """Create tables, constraints and triggers, then insert seed data if empty."""
    with connect() as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(SCHEMA)
        _seed(conn)


# ---------------------------------------------------------------------------
# Availability helpers
# ---------------------------------------------------------------------------

def health_check() -> tuple[bool, float]:
    """Run a trivial query. Returns (is_healthy, latency in milliseconds)."""
    started = time.perf_counter()
    try:
        with connect() as conn:
            conn.execute("SELECT 1").fetchone()
        return True, (time.perf_counter() - started) * 1000
    except sqlite3.Error:
        return False, (time.perf_counter() - started) * 1000


def last_write_time() -> str | None:
    """Timestamp of the most recent change recorded anywhere in the database."""
    with connect() as conn:
        row = conn.execute(
            "SELECT MAX(ts) FROM ("
            " SELECT MAX(timestamp) AS ts FROM logs"
            " UNION ALL SELECT MAX(COALESCE(updated_at, date_added)) FROM patients)"
        ).fetchone()
    return row[0]


def backup_bytes() -> bytes:
    """Consistent snapshot of the whole database using SQLite's online backup API."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "snapshot.db"
        snapshot = sqlite3.connect(path)
        try:
            with connect() as conn:
                conn.backup(snapshot)
            # Rollback-journal mode makes the file self-contained (no -wal sidecar).
            snapshot.execute("PRAGMA journal_mode = DELETE")
        finally:
            snapshot.close()
        return path.read_bytes()
