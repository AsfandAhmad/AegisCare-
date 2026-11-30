"""Patient data access. Each function returns only the columns a given view needs."""

import pandas as pd

from .audit import append_log
from .auth import User
from .db import connect, utc_now
from .privacy import REDACTED, mask_contact, pseudonym_for
from .rbac import Permission, authorize
from .security import decrypt, encrypt
from .validation import clean, validate_fields

EDITABLE_FIELDS = ("name", "contact", "diagnosis")


class ValidationError(ValueError):
    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors))
        self.errors = errors


class RecordNotFound(LookupError):
    pass


def _rows(sql: str, params=()) -> list:
    with connect() as conn:
        return conn.execute(sql, params).fetchall()


def fetch_raw() -> pd.DataFrame:
    """Decrypted records (admin only)."""
    rows = _rows("SELECT * FROM patients ORDER BY patient_id")
    return pd.DataFrame(
        [
            {
                "patient_id": r["patient_id"],
                "name": decrypt(r["name"]),
                "contact": decrypt(r["contact"]),
                "diagnosis": decrypt(r["diagnosis"]),
                "anonymized_name": r["anonymized_name"],
                "anonymized_contact": r["anonymized_contact"],
                "date_added": r["date_added"],
                "updated_at": r["updated_at"],
            }
            for r in rows
        ],
        columns=[
            "patient_id", "name", "contact", "diagnosis", "anonymized_name",
            "anonymized_contact", "date_added", "updated_at",
        ],
    )


def fetch_encrypted() -> pd.DataFrame:
    """Records exactly as stored on disk (Fernet ciphertext)."""
    rows = _rows(
        "SELECT patient_id, name, contact, diagnosis, date_added FROM patients ORDER BY patient_id"
    )
    return pd.DataFrame([dict(r) for r in rows],
                        columns=["patient_id", "name", "contact", "diagnosis", "date_added"])


def fetch_anonymized() -> pd.DataFrame:
    """De-identified records: pseudonym, masked contact, diagnosis. No real identifiers."""
    rows = _rows(
        "SELECT anonymized_name, anonymized_contact, diagnosis, date_added "
        "FROM patients WHERE anonymized_name IS NOT NULL ORDER BY patient_id"
    )
    return pd.DataFrame(
        [
            {
                "patient": r["anonymized_name"],
                "contact": r["anonymized_contact"],
                "diagnosis": decrypt(r["diagnosis"]),
                "date_added": r["date_added"],
            }
            for r in rows
        ],
        columns=["patient", "contact", "diagnosis", "date_added"],
    )


def fetch_restricted() -> pd.DataFrame:
    """Sensitive fields fully redacted; only non-identifying metadata shown (receptionist)."""
    rows = _rows(
        "SELECT patient_id, date_added, updated_at FROM patients ORDER BY patient_id"
    )
    return pd.DataFrame(
        [
            {
                "patient_id": r["patient_id"],
                "name": REDACTED,
                "contact": REDACTED,
                "diagnosis": REDACTED,
                "date_added": r["date_added"],
                "updated_at": r["updated_at"],
            }
            for r in rows
        ],
        columns=["patient_id", "name", "contact", "diagnosis", "date_added", "updated_at"],
    )


def count_pending_anonymization() -> int:
    return _rows("SELECT COUNT(*) FROM patients WHERE anonymized_name IS NULL")[0][0]


def anonymize_pending(user: User) -> int:
    """Fill pseudonym and masked contact for every record not yet anonymized."""
    authorize(user, Permission.ANONYMIZE)
    with connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        rows = conn.execute(
            "SELECT patient_id, contact FROM patients WHERE anonymized_name IS NULL"
        ).fetchall()
        if not rows:
            return 0
        now = utc_now()
        conn.executemany(
            "UPDATE patients SET anonymized_name = ?, anonymized_contact = ?, "
            "updated_at = ?, updated_by = ? WHERE patient_id = ?",
            [
                (pseudonym_for(r["patient_id"]), mask_contact(decrypt(r["contact"])),
                 now, user.user_id, r["patient_id"])
                for r in rows
            ],
        )
        ids = ", ".join(str(r["patient_id"]) for r in rows)
        append_log(conn, "anonymize", user.user_id, user.role,
                   f"Anonymized {len(rows)} record(s): patient_id {ids}")
    return len(rows)


# ---------------------------------------------------------------------------
# Write operations. Each change and its audit entry commit in one transaction,
# so a record can never change without a matching log entry. Log details name
# the record and fields only, never the personal data itself.
# ---------------------------------------------------------------------------

def add_patient(user: User, name: str, contact: str, diagnosis: str,
                consent: bool = False) -> int:
    """Create a record. Requires the patient's recorded consent (GDPR lawful basis)."""
    authorize(user, Permission.ADD_PATIENT)
    fields = {"name": clean(name), "contact": clean(contact), "diagnosis": clean(diagnosis)}
    errors = validate_fields(fields)
    if not consent:
        errors.append("Patient consent to data processing must be confirmed.")
    if errors:
        raise ValidationError(errors)

    with connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        cursor = conn.execute(
            "INSERT INTO patients (name, contact, diagnosis, date_added, created_by) "
            "VALUES (?, ?, ?, ?, ?)",
            (encrypt(fields["name"]), encrypt(fields["contact"]),
             encrypt(fields["diagnosis"]), utc_now(), user.user_id),
        )
        patient_id = cursor.lastrowid
        append_log(conn, "add", user.user_id, user.role,
                   f"Added patient_id {patient_id} (patient consent confirmed)")
    return patient_id


def update_patient(user: User, patient_id: int, changes: dict[str, str]) -> list[str]:
    """Update only the non-empty fields given. Returns the list of changed field names.

    Values are write-only: the caller never needs to read the current data, so
    roles without read access (receptionist) can still correct records.
    """
    authorize(user, Permission.EDIT_PATIENT)
    unknown = set(changes) - set(EDITABLE_FIELDS)
    if unknown:
        raise ValidationError([f"Field(s) not editable: {', '.join(sorted(unknown))}"])

    fields = {k: clean(v) for k, v in changes.items() if clean(v)}
    if not fields:
        raise ValidationError(["Enter at least one new value to update."])
    errors = validate_fields(fields)
    if errors:
        raise ValidationError(errors)

    with connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT anonymized_name FROM patients WHERE patient_id = ?", (patient_id,)
        ).fetchone()
        if row is None:
            raise RecordNotFound(f"No patient with ID {patient_id}")

        assignments = {k: encrypt(v) for k, v in fields.items()}
        # Keep the masked contact consistent with the new contact.
        if "contact" in fields and row["anonymized_name"] is not None:
            assignments["anonymized_contact"] = mask_contact(fields["contact"])
        assignments["updated_at"] = utc_now()
        assignments["updated_by"] = user.user_id

        set_clause = ", ".join(f"{col} = ?" for col in assignments)
        conn.execute(
            f"UPDATE patients SET {set_clause} WHERE patient_id = ?",
            (*assignments.values(), patient_id),
        )
        changed = sorted(fields)
        append_log(conn, "update", user.user_id, user.role,
                   f"Updated patient_id {patient_id}: fields {', '.join(changed)}")
    return changed


def patient_ids() -> list[int]:
    return [r[0] for r in _rows("SELECT patient_id FROM patients ORDER BY patient_id")]
