"""Data masking and pseudonymization helpers (pure functions)."""

import re

ANON_PREFIX = "ANON_"
ANON_OFFSET = 1000
REDACTED = "●●●● restricted"


def pseudonym_for(patient_id: int) -> str:
    """Stable pseudonym that replaces the patient's name, e.g. ANON_1021."""
    return f"{ANON_PREFIX}{ANON_OFFSET + int(patient_id)}"


def mask_contact(contact: str | None) -> str:
    """Keep only the last 4 digits: '0333-555-4592' -> 'XXX-XXX-4592'."""
    digits = re.sub(r"\D", "", contact or "")
    if len(digits) < 4:
        return "XXX-XXX-XXXX"
    return f"XXX-XXX-{digits[-4:]}"

