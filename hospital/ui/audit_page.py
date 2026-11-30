"""Integrity Audit Log (admin only)."""

from datetime import date, datetime, time, timedelta, timezone

import streamlit as st

from .. import config
from ..audit import fetch_logs, verify_chain
from ..db import LOG_ACTIONS
from ..rbac import Permission
from . import art
from .session import log_view_once, require_permission
from .theme import caption, int_or_dash, notice, page_header, pill, short_ts, stat_cards, table


def _chain_status() -> None:
    status = verify_chain()
    if status.valid:
        stat_cards([
            ("Hash chain", "Verified", "shield"),
            ("Entries checked", status.entries_checked, "record"),
            ("Algorithm", "SHA-256", "lock"),
        ])
    else:
        notice("danger",
               f"TAMPERING DETECTED at log_id {status.first_broken_id}: {status.reason}. "
               "Entries from this point on cannot be trusted.")


def _utc_bound(d: date) -> str:
    return datetime.combine(d, time.min, tzinfo=timezone.utc).isoformat(timespec="seconds")


def render_audit() -> None:
    require_permission(Permission.VIEW_AUDIT_LOG)
    log_view_once("audit_log", "Viewed integrity audit log")
    page_header(
        "Admin only · Accountability", "Integrity Audit Log",
        "Every login, view, change and export. Append-only and chained with SHA-256 so tampering is detectable.",
        art.shield_log(),
    )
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
    caption(f"{len(df)} entries match the filters")
    table(
        df,
        labels={"log_id": "#", "user_id": "uid"},
        formatters={"timestamp": short_ts, "user_id": int_or_dash,
                    "action": lambda v: pill(v, "alert" if v in ("login_failed", "error") else "")},
        mono=("entry_hash",),
    )
