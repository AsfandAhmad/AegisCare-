"""Central configuration. Values can be overridden with environment variables."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("HOSPITAL_DATA_DIR", BASE_DIR / "data"))
DB_PATH = DATA_DIR / "hospital.db"
KEY_PATH = DATA_DIR / "secret.key"

# Fernet key may be supplied via env var instead of the key file.
FERNET_KEY_ENV = "HOSPITAL_FERNET_KEY"

ROLES = ("admin", "doctor", "receptionist")

# Password hashing (PBKDF2-HMAC-SHA256)
PBKDF2_ITERATIONS = 200_000
SALT_BYTES = 16

# GDPR data retention period for patient records (days)
RETENTION_DAYS = int(os.getenv("HOSPITAL_RETENTION_DAYS", "365"))

# SQLite busy timeout (seconds) keeps the app responsive under concurrent access
DB_TIMEOUT = 10.0

# Product brand: "Aegis" (the shield of Greek myth) + "Care" (healthcare).
PRODUCT_NAME = "AegisCare"
PRODUCT_TAGLINE = "Shielding every patient record"
PRODUCT_KIND = "Hospital Information System"
APP_TITLE = f"{PRODUCT_NAME} · {PRODUCT_KIND}"

# Authentication hardening
SESSION_TIMEOUT_MINUTES = int(os.getenv("HOSPITAL_SESSION_TIMEOUT", "15"))
MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_SECONDS = 60

# GDPR: bump this when the privacy notice changes so every user re-consents.
PRIVACY_NOTICE_VERSION = "1.0"

# Analytics auto-refresh interval (seconds)
ANALYTICS_REFRESH_SECONDS = 10
