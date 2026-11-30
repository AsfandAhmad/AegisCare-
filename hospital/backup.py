"""Data export and backup. Every export is authorized and written to the audit log."""

from .audit import fetch_logs, log_action
from .auth import User
from .db import backup_bytes
from .patients import fetch_anonymized, fetch_encrypted, fetch_raw
from .rbac import Permission, authorize


def _csv(df) -> bytes:
    return df.to_csv(index=False).encode("utf-8")


def _log_export(user: User, what: str) -> None:
    log_action("export", user.user_id, user.role, f"Exported {what}")


def anonymized_csv(user: User) -> bytes:
    authorize(user, Permission.EXPORT_DATA)
    data = _csv(fetch_anonymized())
    _log_export(user, "anonymized patient records (CSV)")
    return data


def encrypted_csv(user: User) -> bytes:
    authorize(user, Permission.EXPORT_DATA)
    data = _csv(fetch_encrypted())
    _log_export(user, "encrypted patient backup (CSV)")
    return data


def raw_csv(user: User, purpose: str) -> bytes:
    authorize(user, Permission.EXPORT_DATA)
    authorize(user, Permission.VIEW_RAW)
    data = _csv(fetch_raw())
    _log_export(user, f"DECRYPTED patient records (CSV). Purpose: {purpose}")
    return data


def audit_csv(user: User) -> bytes:
    authorize(user, Permission.EXPORT_DATA)
    data = _csv(fetch_logs())
    _log_export(user, "integrity audit log (CSV)")
    return data


def database_backup(user: User) -> bytes:
    authorize(user, Permission.EXPORT_DATA)
    data = backup_bytes()
    _log_export(user, "full database snapshot (.db)")
    return data
