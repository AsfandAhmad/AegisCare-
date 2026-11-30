"""Add / edit patient records (receptionist and admin)."""

import sqlite3

import streamlit as st

from .. import config
from ..patients import (
    RecordNotFound,
    ValidationError,
    add_patient,
    patient_ids,
    update_patient,
)
from ..rbac import Permission, PermissionDenied, has_permission
from . import art
from .session import current_user
from .theme import caption, notice, page_header, section


def _show_errors(errors: list[str]) -> None:
    for error in errors:
        notice("danger", error)


def _add_form(user) -> None:
    section("Register new patient")
    with st.form("add_patient", clear_on_submit=True):
        name = st.text_input("Full name")
        contact = st.text_input("Contact number", placeholder="0333-555-4592")
        diagnosis = st.text_input("Diagnosis")
        consent = st.checkbox(
            "Patient has been informed and consents to processing of their data "
            f"(retained for {config.RETENTION_DAYS} days)."
        )
        if not st.form_submit_button("Register patient", type="primary", width="stretch"):
            return
    try:
        patient_id = add_patient(user, name, contact, diagnosis, consent)
        notice("success", f"Patient added with ID {patient_id}. Data is encrypted at rest.")
    except ValidationError as exc:
        _show_errors(exc.errors)
    except PermissionDenied as exc:
        notice("danger", str(exc))
    except sqlite3.Error:
        notice("danger", "Database error: the record was not saved. Please retry.")


def _edit_form(user) -> None:
    section("Update existing patient")
    caption(
        "Fields are write-only: enter only the values you want to change. "
        "Blank fields stay unchanged and current values are never displayed."
    )
    ids = patient_ids()
    if not ids:
        notice("info", "No patient records yet.")
        return
    with st.form("edit_patient", clear_on_submit=True):
        patient_id = st.selectbox("Patient ID", ids)
        name = st.text_input("New full name")
        contact = st.text_input("New contact number")
        diagnosis = st.text_input("New diagnosis")
        if not st.form_submit_button("Save changes", type="primary", width="stretch"):
            return
    try:
        changed = update_patient(
            user, patient_id, {"name": name, "contact": contact, "diagnosis": diagnosis}
        )
        notice("success", f"Patient {patient_id} updated: {', '.join(changed)}.")
    except ValidationError as exc:
        _show_errors(exc.errors)
    except (RecordNotFound, PermissionDenied) as exc:
        notice("danger", str(exc))
    except sqlite3.Error:
        notice("danger", "Database error: changes were not saved. Please retry.")


def render_records() -> None:
    user = current_user()
    page_header(
        "Front desk", "Manage Records",
        "Register patients and correct their details. Everything is validated, encrypted and logged.",
        art.clipboard(),
    )
    left, right = st.columns(2, gap="large")
    with left:
        if has_permission(user.role, Permission.ADD_PATIENT):
            _add_form(user)
    with right:
        if has_permission(user.role, Permission.EDIT_PATIENT):
            _edit_form(user)
