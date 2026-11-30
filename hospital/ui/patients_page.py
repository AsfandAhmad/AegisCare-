"""Patient records page. What is shown depends entirely on the user's role."""

import streamlit as st

from ..audit import log_action
from ..patients import (
    anonymize_pending,
    count_pending_anonymization,
    fetch_anonymized,
    fetch_encrypted,
    fetch_raw,
    fetch_restricted,
)
from ..rbac import Permission, has_permission
from . import art
from .session import current_user, log_view_once
from .theme import caption, notice, page_header, pill, short_ts, stat_cards, table

_REVEAL_KEY = "raw_reveal_reason"


def _anonymized_view() -> None:
    log_view_once("anonymized", "Viewed anonymized patient records")
    pending = count_pending_anonymization()
    if pending:
        notice("warning", f"{pending} record(s) are pending anonymization by an administrator "
                          "and are hidden from this view.")
    table(fetch_anonymized(),
          formatters={"patient": lambda v: pill(v, "solid"), "date_added": short_ts},
          empty="No anonymized records available yet.")


def _restricted_view() -> None:
    log_view_once("restricted", "Viewed restricted patient list")
    caption("Sensitive fields are redacted for your role. Use the record ID to edit.")
    table(fetch_restricted(), formatters={"date_added": short_ts, "updated_at": short_ts})


def _raw_view() -> None:
    user = current_user()
    reason = st.session_state.get(_REVEAL_KEY)

    if not reason:
        notice("info", "Raw data is encrypted at rest. Decrypting it is logged together with "
                       "the stated purpose (GDPR accountability).")
        with st.form("reveal_form"):
            purpose = st.text_input("Purpose of access", placeholder="e.g. Billing dispute #4411")
            if st.form_submit_button("Decrypt & reveal", type="primary"):
                if len(purpose.strip()) < 5:
                    notice("danger", "Please state a purpose (at least 5 characters).")
                else:
                    st.session_state[_REVEAL_KEY] = purpose.strip()
                    log_action("decrypt", user.user_id, user.role,
                               f"Decrypted raw patient data. Purpose: {purpose.strip()}")
                    st.rerun()
        return

    left, right = st.columns([4, 1], vertical_alignment="center")
    with left:
        caption(f"Access purpose: {reason}")
    if right.button("Hide raw data", width="stretch"):
        del st.session_state[_REVEAL_KEY]
        st.rerun()
    table(fetch_raw(), formatters={
        "anonymized_name": lambda v: pill(v, "solid") if v else pill("pending"),
        "date_added": short_ts, "updated_at": short_ts,
    })


def _encrypted_view() -> None:
    log_view_once("encrypted", "Viewed encrypted storage representation")
    caption("Exactly what is stored in the database: Fernet ciphertext (AES-128-CBC + HMAC-SHA256).")
    table(fetch_encrypted(), mono=("name", "contact", "diagnosis"),
          formatters={"date_added": short_ts})


def _anonymize_control() -> None:
    user = current_user()
    pending = count_pending_anonymization()
    col1, col2 = st.columns([3, 1], vertical_alignment="center")
    with col1:
        stat_cards([("Records pending anonymization", pending, "pending")], dark_first=pending > 0)
    if col2.button("Anonymize Data", type="primary", disabled=pending == 0, width="stretch"):
        count = anonymize_pending(user)
        st.toast(f"Anonymized {count} record(s).")
        st.rerun()


def render_patients() -> None:
    user = current_user()
    page_header(
        "Medical records", "Patient Records",
        "What you see depends on your role: identities are encrypted at rest and masked by default.",
        art.folder_patient(),
    )

    if has_permission(user.role, Permission.VIEW_RAW):
        if has_permission(user.role, Permission.ANONYMIZE):
            _anonymize_control()
        tab_anon, tab_raw, tab_enc = st.tabs(
            ["Anonymized", "Raw (decrypted)", "Encrypted storage"]
        )
        with tab_anon:
            _anonymized_view()
        with tab_raw:
            _raw_view()
        with tab_enc:
            _encrypted_view()
    elif has_permission(user.role, Permission.VIEW_ANONYMIZED):
        _anonymized_view()
    elif has_permission(user.role, Permission.VIEW_PATIENT_LIST):
        _restricted_view()
    else:
        notice("danger", "Access denied: your role cannot view patient records.")
