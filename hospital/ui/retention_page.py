"""GDPR data retention timer and purge (admin only)."""

import sqlite3

import streamlit as st

from .. import config
from ..gdpr import purge_expired, retention_status
from ..rbac import Permission
from .session import log_view_once, require_permission


def render_retention() -> None:
    user = require_permission(Permission.MANAGE_RETENTION)
    log_view_once("retention", "Viewed data retention status")
    st.title("Data Retention")
    st.caption(
        f"Patient records are kept for {config.RETENTION_DAYS} days after they are added "
        "(GDPR storage limitation). Expired records must be erased."
    )

    df = retention_status()
    expired = int((df["status"] == "EXPIRED").sum())
    soon = int((df["status"] == "Expiring soon").sum())
    active = df[df["status"] != "EXPIRED"]

    c1, c2, c3 = st.columns(3)
    c1.metric("Expired records", expired)
    c2.metric("Expiring within 30 days", soon)
    c3.metric("Next expiry in", f"{int(active['days_left'].min())} days" if not active.empty else "—")

    st.dataframe(
        df.drop(columns=["patient_id"]),
        hide_index=True,
        width="stretch",
        column_config={
            "retention_used": st.column_config.ProgressColumn(
                "Retention used", min_value=0.0, max_value=1.0, format="percent"
            ),
            "days_left": st.column_config.NumberColumn("Days left"),
        },
    )

    if expired:
        st.warning(f"{expired} record(s) have exceeded the retention period.")
        confirm = st.checkbox("I understand that purging permanently deletes these records.")
        if st.button("Purge expired records", type="primary", disabled=not confirm,
                     icon=":material/delete_forever:"):
            try:
                deleted = purge_expired(user)
                st.toast(f"Purged {len(deleted)} record(s).")
                st.rerun()
            except sqlite3.Error:
                st.error("Database error: purge was not completed. No records were deleted.")
    else:
        st.success("No records exceed the retention period.")
