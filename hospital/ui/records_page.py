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
from .session import current_user


def _show_errors(errors: list[str]) -> None:
    for error in errors:
        st.error(error)


def _add_form(user) -> None:
    st.subheader("Add patient")
    with st.form("add_patient", clear_on_submit=True):
        name = st.text_input("Full name")
        contact = st.text_input("Contact number", placeholder="0333-555-4592")
        diagnosis = st.text_input("Diagnosis")
        consent = st.checkbox(
            "Patient has been informed and consents to processing of their data "
            f"(retained for {config.RETENTION_DAYS} days)."
        )
        if not st.form_submit_button("Add record", type="primary", icon=":material/person_add:"):
            return
    try:
        patient_id = add_patient(user, name, contact, diagnosis, consent)
        st.success(f"Patient added with ID {patient_id}. Data is encrypted at rest.")
    except ValidationError as exc:
        _show_errors(exc.errors)
    except PermissionDenied as exc:
        st.error(str(exc))
    except sqlite3.Error:
        st.error("Database error: the record was not saved. Please retry.")


def _edit_form(user) -> None:
    st.subheader("Edit patient")
    st.caption(
        "Fields are write-only: enter only the values you want to change. "
        "Blank fields stay unchanged and current values are never displayed."
    )
    ids = patient_ids()
    if not ids:
        st.info("No patient records yet.")
        return
    with st.form("edit_patient", clear_on_submit=True):
        patient_id = st.selectbox("Patient ID", ids)
        name = st.text_input("New full name")
        contact = st.text_input("New contact number")
        diagnosis = st.text_input("New diagnosis")
        if not st.form_submit_button("Save changes", type="primary", icon=":material/save:"):
            return
    try:
        changed = update_patient(
            user, patient_id, {"name": name, "contact": contact, "diagnosis": diagnosis}
        )
        st.success(f"Patient {patient_id} updated: {', '.join(changed)}.")
    except ValidationError as exc:
        _show_errors(exc.errors)
    except (RecordNotFound, PermissionDenied) as exc:
        st.error(str(exc))
    except sqlite3.Error:
        st.error("Database error: changes were not saved. Please retry.")


def render_records() -> None:
    user = current_user()
    st.title("Manage Records")
    left, right = st.columns(2, gap="large")
    with left:
        if has_permission(user.role, Permission.ADD_PATIENT):
            _add_form(user)
    with right:
        if has_permission(user.role, Permission.EDIT_PATIENT):
            _edit_form(user)
