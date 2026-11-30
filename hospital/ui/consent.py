"""GDPR consent banner shown once per user per privacy-notice version."""

import streamlit as st

from .. import config
from ..gdpr import record_consent
from . import art
from .session import logout
from .theme import page_header

NOTICE = f"""
**Privacy notice (v{config.PRIVACY_NOTICE_VERSION})**

This system processes special-category personal data (health data) under
GDPR Art. 9(2)(h) for the provision of health care. By continuing you confirm that you will:

- access patient data **only** when required for your duties (*purpose limitation*);
- view no more data than necessary (*data minimization*); identities are masked by default;
- not copy, photograph or share patient data outside this system.

All of your actions (logins, views, edits, exports) are recorded in a tamper-evident
audit log. Patient records are deleted automatically after **{config.RETENTION_DAYS} days**
(*storage limitation*).
"""


def render_consent_banner(user) -> None:
    page_header(
        "GDPR · Privacy notice", "Before you continue",
        f"Welcome, {user.username}. Please read and accept how patient data is handled here.",
        art.document_sign(),
    )
    with st.container(border=True):
        st.markdown(NOTICE)
        accept, decline, _ = st.columns([1, 1, 3])
        if accept.button("I accept", type="primary", width="stretch"):
            record_consent(user)
            st.rerun()
        if decline.button("Decline & log out", width="stretch"):
            logout("Declined privacy notice")
            st.rerun()
