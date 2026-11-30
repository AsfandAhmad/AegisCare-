"""Session state helpers: current user, logout, idle timeout, permission guard."""

import time

import streamlit as st

from .. import config
from ..audit import log_action
from ..auth import User
from ..rbac import Permission, has_permission
from .theme import notice

_USER_KEY = "user"
_ACTIVITY_KEY = "last_activity"


def current_user() -> User | None:
    return st.session_state.get(_USER_KEY)


def login_user(user: User) -> None:
    st.session_state[_USER_KEY] = user
    st.session_state[_ACTIVITY_KEY] = time.time()


def logout(reason: str = "User logged out") -> None:
    user = current_user()
    if user:
        log_action("logout", user.user_id, user.role, reason)
    # Clear everything so no decrypted data lingers in the session.
    for key in list(st.session_state.keys()):
        del st.session_state[key]


def enforce_idle_timeout() -> bool:
    """Log the user out after inactivity. Returns True if a timeout occurred."""
    user = current_user()
    if not user:
        return False
    last = st.session_state.get(_ACTIVITY_KEY, time.time())
    if time.time() - last > config.SESSION_TIMEOUT_MINUTES * 60:
        logout(f"Session expired after {config.SESSION_TIMEOUT_MINUTES} min of inactivity")
        st.session_state["timeout_notice"] = True
        return True
    st.session_state[_ACTIVITY_KEY] = time.time()
    return False


def log_view_once(view_key: str, details: str) -> None:
    """Log a 'view' action once per session per view, not on every rerun."""
    user = current_user()
    seen = st.session_state.setdefault("_logged_views", set())
    if user and view_key not in seen:
        log_action("view", user.user_id, user.role, details)
        seen.add(view_key)


def require_permission(permission: Permission) -> User:
    """Stop rendering the page unless the current user holds the permission."""
    user = current_user()
    if not user or not has_permission(user.role, permission):
        if user:
            log_action(
                "error",
                user.user_id,
                user.role,
                f"Access denied: missing permission '{permission.value}'",
            )
        notice("danger", "Access denied: your role is not permitted to view this page.")
        st.stop()
    return user
