import sqlite3

import pytest

from hospital import backup
from hospital.audit import fetch_logs, verify_chain
from hospital.db import connect, health_check, last_write_time
from hospital.gdpr import has_consented, purge_expired, record_consent, retention_status
from hospital.rbac import PermissionDenied


def test_health_and_last_sync():
    ok, latency = health_check()
    assert ok and latency >= 0
    assert last_write_time() is not None


def test_database_backup_is_self_contained(admin):
    data = backup.database_backup(admin)
    snapshot = sqlite3.connect(":memory:")
    snapshot.deserialize(data)
    assert snapshot.execute("SELECT COUNT(*) FROM patients").fetchone()[0] == 5


def test_exports_are_authorized_and_logged(admin, doctor):
    assert backup.encrypted_csv(admin).startswith(b"patient_id,name")
    assert b"John Carter" in backup.raw_csv(admin, "Subject access request")
    with pytest.raises(PermissionDenied):
        backup.audit_csv(doctor)
    exports = fetch_logs(actions=["export"])
    assert len(exports) == 2
    assert "Purpose: Subject access request" in " ".join(exports["details"])


def test_consent_recorded_per_user(doctor, receptionist):
    assert not has_consented(doctor)
    record_consent(doctor)
    assert has_consented(doctor) and not has_consented(receptionist)


def test_retention_purge(admin, receptionist):
    status = retention_status()
    assert (status["status"] == "EXPIRED").sum() == 1  # seed record added 400 days ago

    with pytest.raises(PermissionDenied):
        purge_expired(receptionist)
    assert purge_expired(admin) == [5]
    assert purge_expired(admin) == []
    with connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM patients").fetchone()[0] == 4
    assert verify_chain().valid
