"""Tamper-evident activity logging.

Every log row stores entry_hash = SHA-256(prev_hash | fields). Changing or
removing any earlier row breaks the chain, which verify_chain() detects.
Database triggers additionally block UPDATE and DELETE on the logs table.
"""

import logging
import sqlite3
from dataclasses import dataclass

import pandas as pd

from .db import connect, utc_now
from .security import sha256_hex

logger = logging.getLogger(__name__)

GENESIS_HASH = "0" * 64


def compute_entry_hash(prev_hash, user_id, role, action, timestamp, details) -> str:
    payload = "|".join(
        str(v) if v is not None else ""
        for v in (prev_hash, user_id, role, action, timestamp, details)
    )
    return sha256_hex(payload)


def append_log(conn: sqlite3.Connection, action: str, user_id=None, role=None,
               details: str = "") -> None:
    """Append a log entry using an existing connection.

    The caller must hold a write lock (BEGIN IMMEDIATE) so the data change and
    its log entry commit atomically and the chain cannot fork.
    """
    row = conn.execute("SELECT entry_hash FROM logs ORDER BY log_id DESC LIMIT 1").fetchone()
    prev_hash = row["entry_hash"] if row else GENESIS_HASH
    timestamp = utc_now()
    entry_hash = compute_entry_hash(prev_hash, user_id, role, action, timestamp, details)
    conn.execute(
        "INSERT INTO logs (user_id, role, action, timestamp, details, prev_hash, entry_hash) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (user_id, role, action, timestamp, details, prev_hash, entry_hash),
    )


def log_action(action: str, user_id=None, role=None, details: str = "") -> bool:
    """Append a standalone entry to the audit log. Returns False if the write failed."""
    try:
        with connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            append_log(conn, action, user_id, role, details)
        return True
    except sqlite3.Error:
        logger.exception("Failed to write audit log entry (action=%s)", action)
        return False


# ---------------------------------------------------------------------------
# Reading and verification
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ChainStatus:
    valid: bool
    entries_checked: int
    first_broken_id: int | None = None
    reason: str = ""


def verify_chain() -> ChainStatus:
    """Recompute every hash and confirm each entry links to its predecessor."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT log_id, user_id, role, action, timestamp, details, prev_hash, entry_hash "
            "FROM logs ORDER BY log_id"
        ).fetchall()

    expected_prev = GENESIS_HASH
    for count, r in enumerate(rows, start=1):
        if r["prev_hash"] != expected_prev:
            return ChainStatus(False, count, r["log_id"], "Link to previous entry is broken")
        recomputed = compute_entry_hash(
            r["prev_hash"], r["user_id"], r["role"], r["action"], r["timestamp"], r["details"]
        )
        if recomputed != r["entry_hash"]:
            return ChainStatus(False, count, r["log_id"], "Entry content was modified")
        expected_prev = r["entry_hash"]
    return ChainStatus(True, len(rows))


def fetch_logs(roles=None, actions=None, start=None, end=None) -> pd.DataFrame:
    """Audit log rows joined with usernames, newest first, with optional filters."""
    sql = (
        "SELECT l.log_id, l.timestamp, l.user_id, u.username, l.role, l.action, l.details, "
        "l.entry_hash FROM logs l LEFT JOIN users u ON u.user_id = l.user_id WHERE 1 = 1"
    )
    params: list = []
    if roles:
        sql += f" AND l.role IN ({', '.join('?' * len(roles))})"
        params += list(roles)
    if actions:
        sql += f" AND l.action IN ({', '.join('?' * len(actions))})"
        params += list(actions)
    if start:
        sql += " AND l.timestamp >= ?"
        params.append(start)
    if end:
        sql += " AND l.timestamp < ?"
        params.append(end)
    sql += " ORDER BY l.log_id DESC"

    with connect() as conn:
        return pd.read_sql_query(sql, conn, params=params)
