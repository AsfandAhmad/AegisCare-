"""Backup & export page (admin only)."""

from datetime import datetime

import streamlit as st

from .. import backup
from ..rbac import Permission
from . import art
from .session import require_permission
from .theme import caption, notice, page_header, section


def _stamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def _download(label: str, producer, file_name: str, mime: str, help_text: str, key: str) -> None:
    # Data is produced lazily on click, so the export is logged only when
    # someone actually downloads it, not on every page render.
    st.download_button(
        label, data=producer, file_name=file_name, mime=mime, help=help_text,
        key=key, on_click="ignore", width="stretch",
    )


def render_export() -> None:
    user = require_permission(Permission.EXPORT_DATA)
    page_header(
        "Availability · Recovery", "Backup & Export",
        "Download recovery copies and reports. Every download is recorded in the audit log.",
        art.database_backup(),
    )

    section("Recovery backups")
    c1, c2 = st.columns(2)
    with c1:
        _download(
            "Encrypted patient backup (CSV)", lambda: backup.encrypted_csv(user),
            f"patients_encrypted_{_stamp()}.csv", "text/csv",
            "Ciphertext as stored. Safe to keep off-site; restoring requires the Fernet key.",
            "dl_encrypted",
        )
    with c2:
        _download(
            "Full database snapshot (.db)", lambda: backup.database_backup(user),
            f"hospital_backup_{_stamp()}.db", "application/x-sqlite3",
            "Consistent SQLite snapshot (users, patients, logs). Patient data stays encrypted.",
            "dl_db",
        )
    notice("info", "Store the encryption key (data/secret.key) separately from backups. "
                   "Without it encrypted fields cannot be recovered; with it, anyone can read them.")

    section("Reports")
    c1, c2 = st.columns(2)
    with c1:
        _download(
            "Anonymized patients (CSV)", lambda: backup.anonymized_csv(user),
            f"patients_anonymized_{_stamp()}.csv", "text/csv",
            "Pseudonymized records suitable for sharing internally.", "dl_anon",
        )
    with c2:
        _download(
            "Integrity audit log (CSV)", lambda: backup.audit_csv(user),
            f"audit_log_{_stamp()}.csv", "text/csv",
            "Complete log including hash chain values for offline verification.", "dl_audit",
        )

    section("Decrypted export")
    notice("warning", "Contains real names, contacts and diagnoses. Export only when strictly "
                      "necessary (GDPR data minimization).")
    purpose = st.text_input("Purpose of export", key="raw_export_purpose",
                            placeholder="e.g. Subject access request #2291").strip()
    if len(purpose) < 5:
        caption("Enter a purpose (at least 5 characters) to enable this download.")
    else:
        _download(
            "Decrypted patients (CSV)", lambda: backup.raw_csv(user, purpose),
            f"patients_decrypted_{_stamp()}.csv", "text/csv",
            "Plaintext export. The stated purpose is logged.", "dl_raw",
        )
