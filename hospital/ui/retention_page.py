"""GDPR data retention timer and purge (admin only)."""

import sqlite3

import streamlit as st

from .. import config
from ..gdpr import purge_expired, retention_status
from ..rbac import Permission
from . import art
from .session import log_view_once, require_permission
from .theme import notice, page_header, pill, progress, stat_cards, table


def render_retention() -> None:
    user = require_permission(Permission.MANAGE_RETENTION)
    log_view_once("retention", "Viewed data retention status")
    page_header(
        "GDPR · Storage limitation", "Data Retention",
        f"Patient records are kept for {config.RETENTION_DAYS} days after they are added. "
        "Expired records must be erased.",
        art.hourglass_calendar(),
    )

    df = retention_status()
    expired = int((df["status"] == "EXPIRED").sum())
    soon = int((df["status"] == "Expiring soon").sum())
    active = df[df["status"] != "EXPIRED"]

    stat_cards([
        ("Expired records", expired, "hourglass"),
        ("Expiring within 30 days", soon, "calendar"),
        ("Next expiry in",
         f"{int(active['days_left'].min())} days" if not active.empty else "—", "pending"),
    ], dark_first=expired > 0)

    status_style = {"EXPIRED": "alert", "Expiring soon": "solid"}
    table(
        df.drop(columns=["patient_id"]),
        labels={"retention_used": "Retention used", "days_left": "Days left"},
        formatters={"retention_used": progress,
                    "status": lambda v: pill(v, status_style.get(v, ""))},
    )

    if expired:
        notice("warning", f"{expired} record(s) have exceeded the retention period.")
        confirm = st.checkbox("I understand that purging permanently deletes these records.")
        if st.button("Purge expired records", type="primary", disabled=not confirm):
            try:
                deleted = purge_expired(user)
                st.toast(f"Purged {len(deleted)} record(s).")
                st.rerun()
            except sqlite3.Error:
                notice("danger", "Database error: purge was not completed. No records were deleted.")
    else:
        notice("success", "No records exceed the retention period.")
