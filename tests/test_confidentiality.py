from hospital.db import connect
from hospital.patients import (
    anonymize_pending,
    fetch_anonymized,
    fetch_raw,
    fetch_restricted,
)
from hospital.privacy import REDACTED, mask_contact, pseudonym_for
from hospital.security import decrypt, encrypt, hash_password, verify_password


def test_password_hash_is_salted_and_verifiable():
    h1, h2 = hash_password("secret"), hash_password("secret")
    assert h1 != h2
    assert verify_password("secret", h1)
    assert not verify_password("wrong", h1)
    assert not verify_password("secret", "garbage")


def test_fernet_round_trip_and_ciphertext_differs():
    token = encrypt("John Carter")
    assert token != "John Carter"
    assert decrypt(token) == "John Carter"
    assert decrypt("not-a-token") == "[DECRYPTION FAILED]"


def test_masking_helpers():
    assert pseudonym_for(21) == "ANON_1021"
    assert mask_contact("0333-555-4592") == "XXX-XXX-4592"
    assert mask_contact("12") == "XXX-XXX-XXXX"


def test_patient_pii_is_encrypted_at_rest():
    with connect() as conn:
        row = conn.execute("SELECT name, contact, diagnosis FROM patients LIMIT 1").fetchone()
    for value in row:
        assert value.startswith("gAAAA")  # Fernet token prefix


def test_doctor_view_hides_identities_until_anonymized(admin):
    assert fetch_anonymized().empty
    anonymize_pending(admin)
    df = fetch_anonymized()
    raw_names = set(fetch_raw()["name"])
    assert len(df) == 5
    assert df["patient"].str.startswith("ANON_").all()
    assert df["contact"].str.startswith("XXX-XXX-").all()
    assert not raw_names & set(df.to_numpy().ravel())


def test_receptionist_view_is_redacted():
    df = fetch_restricted()
    assert (df[["name", "contact", "diagnosis"]] == REDACTED).all().all()
