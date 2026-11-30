"""Integrity Audit Log (admin only)."""

from datetime import date, datetime, time, timedelta, timezone

import streamlit as st

from .. import config
from ..audit import fetch_logs, verify_chain
from ..db import LOG_ACTIONS
from ..rbac import Permission
from .session import log_view_once, require_permission


def _chain_status() -> None:
    status = verify_chain()
    if status.valid:
        st.success(
            f"Integrity verified: all {status.entries_checked} log entries form an "
            "unbroken SHA-256 hash chain.",
            icon=":material/verified_user:",
        )
    else:
        st.error(
            f"TAMPERING DETECTED at log_id {status.first_broken_id}: {status.reason}. "
            "Entries from this point on cannot be trusted.",
            icon=":material/gpp_bad:",
        )


def _utc_bound(d: date) -> str:
    return datetime.combine(d, time.min, tzinfo=timezone.utc).isoformat(timespec="seconds")


def render_audit() -> None:
    require_permission(Permission.VIEW_AUDIT_LOG)
    log_view_once("audit_log", "Viewed integrity audit log")
    st.title("Integrity Audit Log")
    _chain_status()

    c1, c2, c3 = st.columns([1, 1.5, 1.5])
    roles = c1.multiselect("Role", config.ROLES)
    actions = c2.multiselect("Action", LOG_ACTIONS)
    today = date.today()
    period = c3.date_input("Date range", (today - timedelta(days=30), today))

    start = end = None
    if isinstance(period, tuple) and len(period) == 2:
        start, end = _utc_bound(period[0]), _utc_bound(period[1] + timedelta(days=1))

    df = fetch_logs(roles, actions, start, end)
    st.caption(f"{len(df)} entries")
    st.dataframe(
        df,
        hide_index=True,
        width="stretch",
        column_config={
            "entry_hash": st.column_config.TextColumn("entry_hash", width="small"),
            "details": st.column_config.TextColumn("details", width="large"),
        },
    )
