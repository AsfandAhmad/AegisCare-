"""GDPR features: staff consent to the privacy notice and data retention."""

from datetime import datetime, timedelta, timezone

import pandas as pd

from . import config
from .audit import append_log, log_action
from .auth import User
from .db import connect
from .privacy import pseudonym_for
from .rbac import Permission, authorize

# ---------------------------------------------------------------------------
# Consent (stored as entries in the tamper-evident audit log)
# ---------------------------------------------------------------------------


def _consent_details() -> str:
    return f"Accepted privacy notice v{config.PRIVACY_NOTICE_VERSION}"


def has_consented(user: User) -> bool:
    with connect() as conn:
        row = conn.execute(
            "SELECT 1 FROM logs WHERE action = 'consent' AND user_id = ? AND details = ? LIMIT 1",
            (user.user_id, _consent_details()),
        ).fetchone()
    return row is not None


def record_consent(user: User) -> None:
    log_action("consent", user.user_id, user.role, _consent_details())


# ---------------------------------------------------------------------------
# Data retention (storage limitation, GDPR Art. 5(1)(e))
# ---------------------------------------------------------------------------


def _expires_at(date_added: str) -> datetime:
    return datetime.fromisoformat(date_added) + timedelta(days=config.RETENTION_DAYS)


def retention_status() -> pd.DataFrame:
    """Per-record retention countdown. Uses pseudonyms, never real names."""
    now = datetime.now(timezone.utc)
    with connect() as conn:
        rows = conn.execute(
            "SELECT patient_id, anonymized_name, date_added FROM patients ORDER BY date_added"
        ).fetchall()

    records = []
    for r in rows:
        expires = _expires_at(r["date_added"])
        days_left = (expires - now).days
        records.append(
            {
                "patient_id": r["patient_id"],
                "patient": r["anonymized_name"] or pseudonym_for(r["patient_id"]) + " (pending)",
                "date_added": r["date_added"][:10],
                "expires_on": expires.date().isoformat(),
                "days_left": max(days_left, 0),
                "retention_used": min(1.0, (now - datetime.fromisoformat(r["date_added"])).days
                                      / config.RETENTION_DAYS),
                "status": "EXPIRED" if days_left < 0 else ("Expiring soon" if days_left <= 30 else "Active"),
            }
        )
    return pd.DataFrame(
        records,
        columns=["patient_id", "patient", "date_added", "expires_on", "days_left",
                 "retention_used", "status"],
    )


def purge_expired(user: User) -> list[int]:
    """Permanently delete records past the retention period. Returns deleted IDs."""
    authorize(user, Permission.MANAGE_RETENTION)
    cutoff = (datetime.now(timezone.utc) - timedelta(days=config.RETENTION_DAYS)).isoformat(
        timespec="seconds"
    )
    with connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        ids = [
            r[0]
            for r in conn.execute(
                "SELECT patient_id FROM patients WHERE date_added < ?", (cutoff,)
            ).fetchall()
        ]
        if not ids:
            return []
        conn.executemany("DELETE FROM patients WHERE patient_id = ?", [(i,) for i in ids])
        append_log(
            conn, "delete", user.user_id, user.role,
            f"Retention purge (>{config.RETENTION_DAYS} days): deleted patient_id "
            + ", ".join(map(str, ids)),
        )
    return ids
