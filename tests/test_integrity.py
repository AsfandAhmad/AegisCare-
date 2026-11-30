import sqlite3

import pytest

from hospital.audit import fetch_logs, log_action, verify_chain
from hospital.auth import authenticate, lockout_remaining
from hospital.db import connect
from hospital.patients import (
    RecordNotFound,
    ValidationError,
    add_patient,
    anonymize_pending,
    update_patient,
)
from hospital.rbac import PermissionDenied
from hospital.security import decrypt


def test_authentication_and_lockout():
    assert authenticate("admin", "admin123").role == "admin"
    assert authenticate("admin", "wrong") is None
    assert authenticate("nobody", "x") is None
    for _ in range(5):
        authenticate("Dr. Bob", "bad")
    assert lockout_remaining("Dr. Bob") > 0
    assert authenticate("Dr. Bob", "doc123") is None  # locked even with right password


def test_rbac_blocks_unauthorized_writes(doctor, receptionist):
    with pytest.raises(PermissionDenied):
        add_patient(doctor, "Jane Roe", "0300-555-1111", "Flu", consent=True)
    with pytest.raises(PermissionDenied):
        anonymize_pending(receptionist)
    assert "Unauthorized attempt" in " ".join(fetch_logs(actions=["error"])["details"])


def test_validation_and_consent(receptionist):
    with pytest.raises(ValidationError) as exc:
        add_patient(receptionist, "X", "abc", "", consent=False)
    assert len(exc.value.errors) == 4
    with pytest.raises(RecordNotFound):
        update_patient(receptionist, 999, {"name": "Valid Name"})


def test_update_is_logged_without_pii_and_remasks_contact(admin, receptionist):
    pid = add_patient(receptionist, "Jane Roe", "0300-555-1111", "Flu", consent=True)
    anonymize_pending(admin)
    assert update_patient(receptionist, pid, {"contact": "0311-222-9999", "name": " "}) == ["contact"]

    with connect() as conn:
        row = conn.execute("SELECT * FROM patients WHERE patient_id = ?", (pid,)).fetchone()
    assert decrypt(row["contact"]) == "0311-222-9999"
    assert row["anonymized_contact"] == "XXX-XXX-9999"

    details = " ".join(fetch_logs()["details"])
    assert f"Updated patient_id {pid}: fields contact" in details
    assert "Jane" not in details and "0311" not in details


def test_db_constraints_block_tampering(admin):
    anonymize_pending(admin)
    log_action("view", 1, "admin", "x")
    for sql in (
        "UPDATE logs SET details = 'edited'",
        "DELETE FROM logs",
        "UPDATE patients SET date_added = 'x' WHERE patient_id = 1",
        "UPDATE patients SET anonymized_name = 'ANON_X' WHERE patient_id = 1",
        "INSERT INTO users (username, password_hash, role, created_at) VALUES ('e','h','root','t')",
    ):
        with pytest.raises(sqlite3.DatabaseError), connect() as conn:
            conn.execute(sql)


def test_hash_chain_detects_tampering():
    for i in range(3):
        log_action("view", 1, "admin", f"entry {i}")
    assert verify_chain().valid

    with connect() as conn:  # simulate an attacker bypassing the trigger
        conn.execute("DROP TRIGGER logs_no_update")
        conn.execute("UPDATE logs SET details = 'forged' WHERE log_id = 2")
    status = verify_chain()
    assert not status.valid and status.first_broken_id == 2
