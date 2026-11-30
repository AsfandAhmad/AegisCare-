"""Credential verification. UI-independent so it can be tested directly."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from . import config
from .audit import log_action
from .db import connect
from .security import hash_password, verify_password

# Hash used when the username does not exist, so a failed lookup costs the
# same time as a wrong password and usernames cannot be enumerated by timing.
_DUMMY_HASH = hash_password("dummy-password-for-timing")


@dataclass(frozen=True)
class User:
    user_id: int
    username: str
    role: str


def _failed_login_details(username: str) -> str:
    return f"Failed login attempt for username '{username}'"


def lockout_remaining(username: str) -> int:
    """Seconds left on a lockout for this username (0 if not locked).

    Based on failed attempts stored in the audit log, so it survives page
    refreshes and new browser sessions.
    """
    username = (username or "").strip()
    if not username:
        return 0
    window_start = (
        datetime.now(timezone.utc) - timedelta(seconds=config.LOCKOUT_SECONDS)
    ).isoformat(timespec="seconds")
    with connect() as conn:
        rows = conn.execute(
            "SELECT timestamp FROM logs WHERE action = 'login_failed' AND details = ? "
            "AND timestamp >= ? ORDER BY log_id DESC LIMIT ?",
            (_failed_login_details(username), window_start, config.MAX_LOGIN_ATTEMPTS),
        ).fetchall()
    if len(rows) < config.MAX_LOGIN_ATTEMPTS:
        return 0
    last_failure = datetime.fromisoformat(rows[0]["timestamp"])
    unlock_at = last_failure + timedelta(seconds=config.LOCKOUT_SECONDS)
    return max(0, int((unlock_at - datetime.now(timezone.utc)).total_seconds()))


def authenticate(username: str, password: str) -> User | None:
    """Return the User on valid credentials, otherwise None. Both outcomes are logged."""
    username = (username or "").strip()
    if not username or not password:
        return None

    if lockout_remaining(username) > 0:
        # Logged with different details so it does not extend the lockout.
        log_action("login_failed", details=f"Login blocked: '{username}' is locked out")
        return None

    with connect() as conn:
        row = conn.execute(
            "SELECT user_id, username, password_hash, role FROM users WHERE username = ?",
            (username,),
        ).fetchone()

    stored_hash = row["password_hash"] if row else _DUMMY_HASH
    valid = verify_password(password, stored_hash) and row is not None

    if valid:
        user = User(row["user_id"], row["username"], row["role"])
        log_action("login", user.user_id, user.role, "Successful login")
        return user

    log_action(
        "login_failed",
        row["user_id"] if row else None,
        row["role"] if row else None,
        _failed_login_details(username),
    )
    return None
