# AegisCare

**Aegis** (the shield) + **Care** (healthcare): *shielding every patient record.*

AegisCare is a Streamlit hospital information system for a community hospital moving from paper to digital records. It shows how the **CIA triad** (Confidentiality, Integrity, Availability) and core **GDPR** principles can be applied to a patient-records system, using Python, Streamlit and SQLite.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Open http://localhost:8501. On first run the app creates `data/hospital.db`, generates an encryption key at `data/secret.key`, and seeds demo users and five fictional patients.

### Fuller demo data

To wipe the database and fill it with random, fictional data that looks like one real working day: 15 patients (a few registered today, a few past or near the end of their retention period), six staff accounts and today's hash-chained activity:

```bash
python scripts/seed_demo_data.py                 # options: --patients 40 --days 30 --seed 7
```

This **deletes** `data/hospital.db` and `data/secret.key` first. Stop the app before running it.

### Demo accounts

| Username      | Password   | Role         |
|---------------|------------|--------------|
| `admin`       | `admin123` | Admin        |
| `Dr. Bob`     | `doc123`   | Doctor       |
| `Alice_recep` | `rec123`   | Receptionist |

These are the credentials from the project brief. They are for demonstration only. The demo-data script adds `Dr. Ayesha` / `doc456`, `Dr. Hamza` / `doc789` (doctors) and `Zara_recep` / `rec456` (receptionist).

## User interface

The dashboard uses a custom monochrome hospital-system design rather than Streamlit's default look: a top navigation bar (brand, role-filtered menu, signed-in user, log out) replaces the sidebar, and each page has a header with an original line-art illustration, stat cards and styled tables. The styling lives in `hospital/ui/theme.py` (CSS and HTML helpers) and the illustrations in `hospital/ui/art.py` (inline SVG, so nothing is downloaded at runtime). Every value placed into custom HTML is escaped with `html.escape`.

### Running the tests

```bash
pip install -r requirements-dev.txt
pytest
```

Each test runs against its own temporary database and key.

## Role permissions

| Capability                               | Admin | Doctor | Receptionist |
|------------------------------------------|:-----:|:------:|:------------:|
| View decrypted (raw) patient data        | ✅    |        |              |
| View anonymized patient data             | ✅    | ✅     |              |
| View redacted patient list (IDs, dates)  |       |        | ✅           |
| Add / edit patient records               | ✅    |        | ✅           |
| Run "Anonymize Data"                     | ✅    |        |              |
| Integrity Audit Log                      | ✅    |        |              |
| Backup & export                          | ✅    |        |              |
| Activity analytics                       | ✅    |        |              |
| Data retention management                | ✅    |        |              |

Permissions are enforced twice: the sidebar only lists pages a role may open, and every data operation calls `authorize()` on the server side, so bypassing the UI does not grant access. Denied attempts are logged.

## How the requirements are met

### 1. Confidentiality

| Requirement | Implementation |
|---|---|
| Encrypt personal data (hashlib / Fernet) | Patient `name`, `contact` and `diagnosis` are stored as **Fernet** ciphertext (AES-128-CBC + HMAC-SHA256). Passwords are hashed with **hashlib** PBKDF2-HMAC-SHA256, 200,000 iterations and a random salt per user. |
| Masking of identifiers | Names become pseudonyms (`ANON_1021`), contacts keep only the last four digits (`XXX-XXX-4592`), and the receptionist sees name, contact and diagnosis as `●●●● restricted`. |
| Admin: raw + anonymized | Admin sees three tabs: anonymized, raw (decrypted) and encrypted storage. Decrypting raw data requires a stated purpose, which is written to the audit log. |
| Doctor: anonymized only | Doctors see pseudonym, masked contact, diagnosis and date. Records that are not yet anonymized are hidden from them. |
| Receptionist: add/edit, no sensitive data | Edit fields are write-only: the receptionist enters new values without ever seeing the current ones. |
| Login page | PBKDF2 verification, constant-time comparison, timing-safe handling of unknown usernames, lockout after 5 failed attempts (60 s), and automatic logout after 15 minutes idle. |

### 2. Integrity

| Requirement | Implementation |
|---|---|
| Activity logs (role, timestamp, action) | Every login, failed login, logout, view, add, update, anonymization, decryption, export, deletion, consent and error is logged with user, role, UTC timestamp and details. |
| Prevent unauthorized changes | CHECK constraints on roles and log actions; triggers make the logs table **append-only** and make a patient's ID, creation date, creator and assigned pseudonym immutable; input validation on every field; server-side permission checks. |
| Tamper evidence | Each log entry stores `entry_hash = SHA-256(prev_hash ‖ fields)`, forming a hash chain. The audit page recomputes the chain and reports the first entry that was altered. |
| Atomic logging | A data change and its log entry are committed in the same transaction, so a record cannot change without a matching log entry. |
| No personal data in logs | Log details name record IDs and changed fields only, for example `Updated patient_id 6: fields contact`. |
| Integrity Audit Log (Admin only) | Filterable by role, action and date range, with a chain verification banner. |

### 3. Availability

| Requirement | Implementation |
|---|---|
| Responsive DB | SQLite in WAL mode with a busy timeout, short-lived connections and indexed log queries. |
| Error handling | `try/except` around login, every write and every page. A failing page shows a friendly message and is logged without taking down the rest of the app. If the database cannot be opened, a "service unavailable" screen with a Retry button is shown. Stack traces are never shown in the browser (`showErrorDetails = "none"`). |
| Backup / CSV export | Encrypted patient CSV, a full consistent `.db` snapshot (SQLite online backup API), anonymized CSV, audit log CSV, and a decrypted CSV that requires a stated purpose. Files are generated on click, and every download is logged. |
| Uptime / last sync in footer | The footer shows database health and latency, server uptime, the time of the last write to the database, and when the page was rendered. |

### Bonus features

- **Fernet encryption for reversible anonymization**: raw data can be recovered by an authorized admin, while the database file on its own reveals nothing.
- **Real-time activity graphs**: actions per day, actions by role, successful vs failed logins and most active users, refreshed every 10 seconds.
- **GDPR consent banner**: staff must accept a versioned privacy notice before using the system, and acceptance is recorded in the audit log. Adding a patient also requires confirming the patient's consent.
- **Data retention timer**: shows a per-record countdown to the end of the retention period (365 days by default) and lets the admin purge expired records with confirmation; the purge is logged.

## Suggested demo walkthrough

1. Log in as **Dr. Bob**, accept the privacy notice, and open **Patient Records**: all five records are pending anonymization, so nothing is shown.
2. Log out. Log in as **admin**, open **Patient Records** and click **Anonymize Data**. Try the **Raw (decrypted)** tab: you must state a purpose first. The **Encrypted storage** tab shows what is actually on disk.
3. Log in as **Dr. Bob** again: the records now appear with `ANON_xxxx` pseudonyms and masked contacts.
4. Log in as **Alice_recep**: patient records are fully redacted. Under **Manage Records**, add a patient (the consent box is required) and change a contact number without seeing the old one.
5. As **admin**, open the **Integrity Audit Log** to see every step above, and the "Integrity verified" banner.
6. Open **Data Retention**: one seeded record (three with the demo-data script) is older than 365 days. Purge it.
7. Open **Backup & Export** and **Activity Analytics**.

### Demonstrating tamper detection

Stop the app, then simulate an attacker with direct database access:

```bash
sqlite3 data/hospital.db "DROP TRIGGER logs_no_update; UPDATE logs SET details='nothing happened' WHERE log_id=3;"
```

Start the app and open the Integrity Audit Log as admin: it reports **TAMPERING DETECTED at log_id 3**. The dashboard overview shows the log as `BROKEN`. Delete `data/` to start fresh; the trigger is recreated on the next start.

## Project structure

```
app.py                      Entry point: init, login, consent gate, navigation, error boundary, footer
hospital/
  config.py                 Paths, roles, timeouts, retention period (env-overridable)
  db.py                     Schema, constraints, triggers, seed data, health check, backup
  security.py               PBKDF2 password hashing, Fernet encryption, key management
  rbac.py                   Permissions, role mapping, server-side authorize()
  auth.py                   Credential verification and lockout
  audit.py                  Hash-chained log writes, chain verification, log queries
  privacy.py                Pseudonymization and masking helpers
  validation.py             Input validation for patient fields
  patients.py               Role-specific reads, anonymization, add/update
  backup.py                 Logged exports and backups
  gdpr.py                   Consent records, retention status and purge
  ui/                       Streamlit pages (login, home, patients, records, audit,
                            export, analytics, retention, consent, footer)
    theme.py                CSS theme and HTML building blocks (header, cards, tables)
    art.py                  Original SVG logo, icons and page illustrations
    navigation.py           Role-aware page registry and top navbar
scripts/seed_demo_data.py   Reset the database with random fictional demo data
tests/                      pytest suite covering C, I, A and GDPR features
.streamlit/config.toml      Hardened Streamlit settings
```

## Database schema

```
users    (user_id PK, username UNIQUE, password_hash, role CHECK, created_at)
patients (patient_id PK, name*, contact*, diagnosis*, anonymized_name UNIQUE,
          anonymized_contact, date_added, updated_at, created_by FK, updated_by FK)
logs     (log_id PK, user_id FK, role, action CHECK, timestamp, details,
          prev_hash, entry_hash)                          -- append-only via triggers

* stored as Fernet ciphertext
```

## Configuration

| Environment variable       | Default        | Purpose |
|----------------------------|----------------|---------|
| `HOSPITAL_DATA_DIR`        | `./data`       | Location of the database and key file |
| `HOSPITAL_FERNET_KEY`      | (key file)     | Supply the Fernet key from a secret manager instead of `data/secret.key` |
| `HOSPITAL_RETENTION_DAYS`  | `365`          | Data retention period |
| `HOSPITAL_SESSION_TIMEOUT` | `15`           | Idle logout, in minutes |

## Limitations and production notes

This is a teaching project. Before real-world use:

- Replace the demo passwords and add user management with password rotation and MFA.
- Keep the Fernet key in a secret manager or HSM (`HOSPITAL_FERNET_KEY`), never next to the database or its backups. Losing the key makes encrypted fields unrecoverable.
- Serve over HTTPS behind a reverse proxy; the app binds to `localhost` by default.
- The hash chain detects tampering but cannot prevent someone with full database and code access from rewriting the entire chain. Periodically anchoring the latest `entry_hash` externally (for example in a separate system or a signed report) closes that gap.
- SQLite suits a single-site deployment. A larger hospital should move to a client-server database with replication.
- The full `.db` backup contains staff password hashes; treat backups as sensitive.
