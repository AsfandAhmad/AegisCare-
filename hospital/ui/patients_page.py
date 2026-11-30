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
from .session import current_user, log_view_once

_REVEAL_KEY = "raw_reveal_reason"


def _anonymized_view() -> None:
    log_view_once("anonymized", "Viewed anonymized patient records")
    pending = count_pending_anonymization()
    if pending:
        st.warning(
            f"{pending} record(s) are pending anonymization by an administrator "
            "and are hidden from this view."
        )
    df = fetch_anonymized()
    if df.empty:
        st.info("No anonymized records available yet.")
    else:
        st.dataframe(df, hide_index=True, width="stretch")


def _restricted_view() -> None:
    log_view_once("restricted", "Viewed restricted patient list")
    st.caption("Sensitive fields are redacted for your role. Use the record ID to edit.")
    st.dataframe(fetch_restricted(), hide_index=True, width="stretch")


def _raw_view() -> None:
    user = current_user()
    reason = st.session_state.get(_REVEAL_KEY)

    if not reason:
        st.info(
            "Raw data is encrypted at rest. Decrypting it is logged together with "
            "the stated purpose (GDPR accountability)."
        )
        with st.form("reveal_form"):
            purpose = st.text_input("Purpose of access", placeholder="e.g. Billing dispute #4411")
            if st.form_submit_button("Decrypt & reveal", icon=":material/lock_open:"):
                if len(purpose.strip()) < 5:
                    st.error("Please state a purpose (at least 5 characters).")
                else:
                    st.session_state[_REVEAL_KEY] = purpose.strip()
                    log_action("decrypt", user.user_id, user.role,
                               f"Decrypted raw patient data. Purpose: {purpose.strip()}")
                    st.rerun()
        return

    st.caption(f"Access purpose: _{reason}_")
    if st.button("Hide raw data", icon=":material/lock:"):
        del st.session_state[_REVEAL_KEY]
        st.rerun()
    st.dataframe(fetch_raw(), hide_index=True, width="stretch")


def _encrypted_view() -> None:
    log_view_once("encrypted", "Viewed encrypted storage representation")
    st.caption("Exactly what is stored in the database: Fernet ciphertext (AES-128-CBC + HMAC-SHA256).")
    st.dataframe(fetch_encrypted(), hide_index=True, width="stretch")


def _anonymize_control() -> None:
    user = current_user()
    pending = count_pending_anonymization()
    col1, col2 = st.columns([3, 1])
    col1.metric("Records pending anonymization", pending)
    if col2.button("Anonymize Data", type="primary", disabled=pending == 0, width="stretch"):
        count = anonymize_pending(user)
        st.toast(f"Anonymized {count} record(s).")
        st.rerun()


def render_patients() -> None:
    user = current_user()
    st.title("Patient Records")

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
        st.error("Access denied: your role cannot view patient records.")
