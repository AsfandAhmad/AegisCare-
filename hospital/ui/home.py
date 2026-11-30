"""Dashboard shown after login: role summary and an at-a-glance overview."""

from datetime import datetime, timezone

import streamlit as st

from ..audit import fetch_logs, verify_chain
from ..gdpr import retention_status
from ..patients import (
    count_pending_anonymization,
    fetch_anonymized,
    fetch_restricted,
    patient_ids,
)
from ..rbac import permissions_for
from . import art
from .session import current_user
from .theme import notice, page_header, pill, section, short_ts, stat_cards, table

ROLE_DESCRIPTIONS = {
    "admin": "Full access to raw and anonymized data, audit logs, exports and analytics.",
    "doctor": "Read-only access to anonymized patient records.",
    "receptionist": "Registers and updates patients without seeing sensitive data.",
}


def _greeting() -> str:
    hour = datetime.now().hour
    return "Good morning" if hour < 12 else "Good afternoon" if hour < 17 else "Good evening"


def _admin_overview() -> None:
    chain = verify_chain()
    expired = int((retention_status()["status"] == "EXPIRED").sum())
    today = datetime.now(timezone.utc).date().isoformat()
    logs_today = fetch_logs(start=f"{today}T00:00:00+00:00")
    stat_cards([
        ("Patient records", len(patient_ids()), "patients"),
        ("Pending anonymization", count_pending_anonymization(), "pending"),
        ("Past retention", expired, "hourglass"),
        ("Audit log", "Verified" if chain.valid else "BROKEN",
         "shield" if chain.valid else "shield_x"),
        ("Actions today", len(logs_today), "activity"),
    ])
    if not chain.valid:
        notice("danger", "The audit log hash chain is broken. Review the Integrity Audit Log.")
    if expired:
        notice("warning", f"{expired} record(s) exceed the retention period. See Retention.")

    section("Recent activity", "Latest 8 audit entries")
    recent = fetch_logs().head(8)[["timestamp", "username", "role", "action", "details"]]
    table(recent, formatters={"timestamp": short_ts, "action": lambda v: pill(v)})


def _doctor_overview() -> None:
    df = fetch_anonymized()
    stat_cards([
        ("Anonymized records", len(df), "patients"),
        ("Awaiting anonymization", count_pending_anonymization(), "pending"),
        ("Identity exposure", "None", "lock"),
    ])
    section("Latest de-identified records", "Names replaced by pseudonyms")
    latest = df.sort_values("date_added", ascending=False).head(8)
    table(latest, formatters={"patient": lambda v: pill(v, "solid"), "date_added": short_ts})


def _receptionist_overview() -> None:
    df = fetch_restricted()
    stat_cards([
        ("Registered patients", len(df), "patients"),
        ("Sensitive fields visible", 0, "lock"),
        ("Your access", "Add / Edit", "record"),
    ])
    section("Latest registrations", "Sensitive fields are redacted for your role")
    latest = df.sort_values("date_added", ascending=False).head(8)
    table(latest, formatters={"date_added": short_ts, "updated_at": short_ts})


def render_home() -> None:
    user = current_user()
    page_header(
        f"Dashboard · {user.role}",
        f"{_greeting()}, {user.username}",
        ROLE_DESCRIPTIONS.get(user.role, ""),
        art.hospital(),
    )

    if user.role == "admin":
        _admin_overview()
    elif user.role == "doctor":
        _doctor_overview()
    elif user.role == "receptionist":
        _receptionist_overview()

    section("Your permissions")
    st.html(" ".join(pill(p) for p in permissions_for(user.role)))
