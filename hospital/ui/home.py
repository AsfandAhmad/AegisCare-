"""Landing page shown after login: role summary and an at-a-glance overview."""

import streamlit as st

from ..audit import verify_chain
from ..gdpr import retention_status
from ..patients import count_pending_anonymization, fetch_anonymized, patient_ids
from ..rbac import permissions_for
from .session import current_user

ROLE_DESCRIPTIONS = {
    "admin": "Full access to raw and anonymized data, audit logs, exports and analytics.",
    "doctor": "Read-only access to anonymized patient records.",
    "receptionist": "Can add and edit patient records but cannot view sensitive data.",
}


def _admin_overview() -> None:
    chain = verify_chain()
    expired = int((retention_status()["status"] == "EXPIRED").sum())
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Patient records", len(patient_ids()))
    c2.metric("Pending anonymization", count_pending_anonymization())
    c3.metric("Past retention", expired)
    c4.metric("Audit log integrity", "Verified" if chain.valid else "BROKEN")
    if not chain.valid:
        st.error("The audit log hash chain is broken. Review the Integrity Audit Log.")
    if expired:
        st.warning(f"{expired} record(s) exceed the retention period. See Data Retention.")


def render_home() -> None:
    user = current_user()
    st.title(f"Welcome, {user.username}")
    st.markdown(f"**Role:** `{user.role}` — {ROLE_DESCRIPTIONS.get(user.role, '')}")

    if user.role == "admin":
        _admin_overview()
    elif user.role == "doctor":
        st.metric("Anonymized records available", len(fetch_anonymized()))
    elif user.role == "receptionist":
        st.metric("Patient records", len(patient_ids()))

    with st.expander("Your permissions"):
        st.write(", ".join(f"`{p}`" for p in permissions_for(user.role)))
