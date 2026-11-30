"""Input validation for patient records (code-level integrity checks)."""

import re

NAME_RE = re.compile(r"^[A-Za-z][A-Za-z .'\-]{1,99}$")
CONTACT_RE = re.compile(r"^\+?[0-9][0-9 \-()]{5,19}$")


def clean(value: str | None) -> str:
    return " ".join((value or "").split())


def validate_name(name: str) -> str | None:
    if not NAME_RE.match(name):
        return "Name must be 2-100 characters: letters, spaces, apostrophes, dots or hyphens."
    return None


def validate_contact(contact: str) -> str | None:
    digits = re.sub(r"\D", "", contact)
    if not CONTACT_RE.match(contact) or not 7 <= len(digits) <= 15:
        return "Contact must be a phone number with 7-15 digits (e.g. 0333-555-4592)."
    return None


def validate_diagnosis(diagnosis: str) -> str | None:
    if not 2 <= len(diagnosis) <= 200:
        return "Diagnosis must be 2-200 characters."
    return None


VALIDATORS = {
    "name": validate_name,
    "contact": validate_contact,
    "diagnosis": validate_diagnosis,
}


def validate_fields(fields: dict[str, str]) -> list[str]:
    """Validate the given (already cleaned) fields. Returns a list of error messages."""
    errors = []
    for field, value in fields.items():
        error = VALIDATORS[field](value)
        if error:
            errors.append(error)
    return errors
