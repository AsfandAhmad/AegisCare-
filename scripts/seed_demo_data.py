"""Reset the app database and fill it with random, fictional demo data.

    python scripts/seed_demo_data.py              # 15 patients, today's activity only
    python scripts/seed_demo_data.py --patients 40 --days 30 --seed 7

WARNING: deletes data/hospital.db and data/secret.key first. All people and
phone numbers are made up (numbers use the fictional 555 exchange).

The script writes through the same schema, encryption, masking and hash-chain
code as the app, so every row is exactly what the app itself would produce:
patient fields are Fernet-encrypted, pseudonyms come from pseudonym_for(), and
the activity history forms a valid SHA-256 chain that verify_chain() accepts.
"""

from __future__ import annotations

import argparse
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from hospital import config, security  # noqa: E402
from hospital.audit import GENESIS_HASH, compute_entry_hash, verify_chain  # noqa: E402
from hospital.db import SCHEMA, connect  # noqa: E402
from hospital.privacy import mask_contact, pseudonym_for  # noqa: E402
from hospital.validation import validate_fields  # noqa: E402

# The first three are the accounts from the assignment brief; the rest add
# realistic variety to the activity analytics.
USERS = (
    ("admin", "admin123", "admin"),
    ("Dr. Bob", "doc123", "doctor"),
    ("Alice_recep", "rec123", "receptionist"),
    ("Dr. Ayesha", "doc456", "doctor"),
    ("Dr. Hamza", "doc789", "doctor"),
    ("Zara_recep", "rec456", "receptionist"),
)

FIRST = ("Ali", "Fatima", "Usman", "Hira", "Bilal", "Sana", "Omar", "Maryam", "Hassan", "Iqra",
         "Saad", "Noor", "Daniyal", "Amna", "Fahad", "Mahnoor", "Talha", "Zainab", "Imran",
         "Rabia", "Junaid", "Areeba", "Kamran", "Laiba", "Waqas", "Emma", "Liam", "Sofia",
         "Noah", "Olivia", "Lucas", "Mia", "Ethan", "Chloe", "Arjun", "Leila", "Mateo", "Yusuf")
LAST = ("Khan", "Ahmed", "Malik", "Hussain", "Qureshi", "Siddiqui", "Sheikh", "Butt", "Raza",
        "Chaudhry", "Iqbal", "Javed", "Mirza", "Abbasi", "Farooq", "Nadeem", "Haider", "Smith",
        "Garcia", "Brown", "Wilson", "Martin", "Lee", "Walker", "Young", "Ali", "Rehman")
DIAGNOSES = (
    "Hypertension", "Type 2 Diabetes", "Asthma", "Migraine", "Fractured Wrist",
    "Seasonal Influenza", "Dengue Fever", "Typhoid Fever", "Gastroenteritis", "Anemia",
    "Hypothyroidism", "Pneumonia", "Bronchitis", "Kidney Stones", "Appendicitis",
    "Lower Back Pain", "Sinusitis", "Allergic Rhinitis", "Urinary Tract Infection",
    "Osteoarthritis", "Conjunctivitis", "Tonsillitis", "Vitamin D Deficiency",
    "Hepatitis B", "Chickenpox", "Eczema", "Ankle Sprain", "Gastritis", "Otitis Media",
    "Iron Deficiency", "Acid Reflux", "Coronary Artery Disease",
)
PURPOSES = ("Insurance claim verification", "Billing dispute review", "Subject access request",
            "Discharge summary preparation", "Referral letter to specialist")


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


def random_patient(rng: random.Random) -> tuple[str, str, str]:
    while True:
        fields = {
            "name": f"{rng.choice(FIRST)} {rng.choice(LAST)}",
            "contact": f"03{rng.randint(0, 49):02d}-555-{rng.randint(0, 9999):04d}",
            "diagnosis": rng.choice(DIAGNOSES),
        }
        if not validate_fields(fields):
            return fields["name"], fields["contact"], fields["diagnosis"]


def patient_ages(rng: random.Random, n: int, today_hours: float) -> list[float]:
    """Days since admission: a few expired, a few expiring soon, a few registered today."""
    ages = [rng.uniform(366, 430) for _ in range(3)]          # past retention
    ages += [rng.uniform(338, 362) for _ in range(3)]         # expiring within 30 days
    ages += [rng.uniform(0.3, max(0.5, today_hours - 0.3)) / 24 for _ in range(4)]  # today, pending
    ages += [rng.uniform(3, 335) for _ in range(max(0, n - len(ages)))]
    return sorted(ages[:n], reverse=True)


def reset_files() -> None:
    for path in (config.DB_PATH, config.DB_PATH.with_name(config.DB_PATH.name + "-wal"),
                 config.DB_PATH.with_name(config.DB_PATH.name + "-shm"), config.KEY_PATH):
        path.unlink(missing_ok=True)
    security.get_fernet.cache_clear()


def build(n_patients: int, days: int, seed: int | None) -> None:
    rng = random.Random(seed)
    now = datetime.now(timezone.utc)
    # `days` calendar days including today; the working day opens at 03:00 UTC (08:00 PKT).
    window_start = (now - timedelta(days=days - 1)).replace(hour=3, minute=0, second=0, microsecond=0)
    if window_start >= now:  # very early in the UTC day: start the window an hour ago
        window_start = now - timedelta(hours=1)
    today_hours = (now - window_start).total_seconds() / 3600 if days == 1 else 24
    events: list[tuple[datetime, int | None, str | None, str, str]] = []

    with connect() as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(SCHEMA)

        # ---- users ----
        for username, password, role in USERS:
            conn.execute(
                "INSERT INTO users (username, password_hash, role, created_at) VALUES (?, ?, ?, ?)",
                (username, security.hash_password(password), role, iso(window_start - timedelta(days=500))),
            )
        users = [dict(r) for r in conn.execute("SELECT user_id, username, role FROM users")]
        by_role = {role: [u for u in users if u["role"] == role] for role in config.ROLES}
        admin = by_role["admin"][0]

        # ---- patients (inserted oldest first so IDs follow admission order) ----
        patients = []
        times = []
        for age in patient_ages(rng, n_patients, today_hours):
            added = now - timedelta(days=age)
            if added > window_start:  # clinic hours for recent registrations
                added = min(now - timedelta(minutes=5),
                            added.replace(hour=rng.randint(4, 12), minute=rng.randint(0, 59)))
            times.append(added)
        for added in sorted(times):  # IDs increase with registration time, as in a real system
            name, contact, diagnosis = random_patient(rng)
            clerk = rng.choice(by_role["receptionist"])
            cur = conn.execute(
                "INSERT INTO patients (name, contact, diagnosis, date_added, created_by) "
                "VALUES (?, ?, ?, ?, ?)",
                (security.encrypt(name), security.encrypt(contact), security.encrypt(diagnosis),
                 iso(added), clerk["user_id"]),
            )
            patients.append({"id": cur.lastrowid, "added": added, "contact": contact,
                             "clerk": clerk, "anon": None, "updated": None})

        legacy = [p for p in patients if p["added"] <= window_start]
        events.append((window_start, admin["user_id"], "admin", "add",
                       f"Imported {len(legacy)} legacy record(s) from the paper archive"))

        # ---- staff sessions, day by day ----
        consented: set[int] = set()
        day = window_start
        while day.date() <= now.date():
            is_weekend = day.weekday() >= 5
            for u in users:
                if rng.random() > (0.35 if is_weekend else 0.9):
                    continue
                # morning shift, and often a second session after lunch
                shifts = [rng.randint(3, 5)] + ([rng.randint(10, 12)] if rng.random() < 0.6 else [])
                for shift_hour in shifts:
                    start = day.replace(hour=shift_hour, minute=rng.randint(0, 59))
                    if start >= now:
                        break
                    t = start
                    if rng.random() < 0.12:  # mistyped password first
                        events.append((t, u["user_id"], u["role"], "login_failed",
                                       f"Failed login attempt for username '{u['username']}'"))
                        t += timedelta(seconds=rng.randint(10, 40))
                    events.append((t, u["user_id"], u["role"], "login", "Successful login"))
                    if u["user_id"] not in consented:
                        t += timedelta(seconds=20)
                        events.append((t, u["user_id"], u["role"], "consent",
                                       f"Accepted privacy notice v{config.PRIVACY_NOTICE_VERSION}"))
                        consented.add(u["user_id"])

                    views = {
                        "admin": ["Viewed anonymized patient records", "Viewed integrity audit log",
                                  "Viewed activity analytics", "Viewed data retention status",
                                  "Viewed encrypted storage representation"],
                        "doctor": ["Viewed anonymized patient records"],
                        "receptionist": ["Viewed restricted patient list"],
                    }[u["role"]]
                    for detail in rng.sample(views, k=rng.randint(1, len(views))):
                        t += timedelta(minutes=rng.randint(1, 25))
                        events.append((t, u["user_id"], u["role"], "view", detail))
                    if u["role"] == "admin" and rng.random() < 0.3:
                        t += timedelta(minutes=rng.randint(2, 20))
                        events.append((t, u["user_id"], "admin", "decrypt",
                                       f"Decrypted raw patient data. Purpose: {rng.choice(PURPOSES)}"))
                    if u["role"] == "admin" and rng.random() < 0.15:
                        t += timedelta(minutes=rng.randint(2, 20))
                        what = rng.choice(["encrypted patient backup (CSV)", "integrity audit log (CSV)",
                                           "full database snapshot (.db)", "anonymized patient records (CSV)"])
                        events.append((t, u["user_id"], "admin", "export", f"Exported {what}"))
                    t += timedelta(minutes=rng.randint(20, 120))
                    if t < now:
                        events.append((t, u["user_id"], u["role"], "logout", "User logged out"))
            # occasional unknown-user probing
            if rng.random() < 0.25:
                t = day.replace(hour=rng.randint(0, 23), minute=rng.randint(0, 59))
                if t < now:
                    events.append((t, None, None, "login_failed",
                                   f"Failed login attempt for username '{rng.choice(['root', 'test', 'administrator', 'doctor'])}'"))
            day += timedelta(days=1)

        # ---- registrations inside the window ----
        for p in patients:
            if p["added"] > window_start:
                c = p["clerk"]
                events.append((p["added"], c["user_id"], c["role"], "add",
                               f"Added patient_id {p['id']} (patient consent confirmed)"))

        # ---- anonymization: legacy batch, then roughly weekly batches ----
        batch_times = [window_start + timedelta(minutes=45)]
        t = window_start + timedelta(days=rng.randint(4, 7))
        while t < now - timedelta(days=3):
            batch_times.append(t.replace(hour=rng.randint(5, 10), minute=rng.randint(0, 59)))
            t += timedelta(days=rng.randint(5, 8))
        for bt in batch_times:
            batch = [p for p in patients if p["anon"] is None and p["added"] < bt]
            if not batch:
                continue
            for p in batch:
                p["anon"] = bt
            events.append((bt, admin["user_id"], "admin", "anonymize",
                           f"Anonymized {len(batch)} record(s): patient_id "
                           + ", ".join(str(p["id"]) for p in batch)))
        for p in patients:
            if p["anon"] is not None:
                conn.execute(
                    "UPDATE patients SET anonymized_name = ?, anonymized_contact = ?, "
                    "updated_at = ?, updated_by = ? WHERE patient_id = ?",
                    (pseudonym_for(p["id"]), mask_contact(p["contact"]), iso(p["anon"]),
                     admin["user_id"], p["id"]),
                )

        # ---- a few corrections by reception ----
        recent = [p for p in patients if p["added"] > window_start - timedelta(days=60)]
        # about one correction per working day (more for longer histories)
        for p in rng.sample(recent, k=min(8, len(recent), 1 + days // 4)):
            earliest = max(p["added"], window_start) + timedelta(hours=2)
            if earliest >= now:
                continue
            when = earliest + (now - earliest) * rng.random()
            clerk = rng.choice(by_role["receptionist"])
            field = rng.choice(["contact", "diagnosis"])
            if field == "contact":
                new = f"03{rng.randint(0, 49):02d}-555-{rng.randint(0, 9999):04d}"
                sets = {"contact": security.encrypt(new)}
                if p["anon"] is not None:  # keep the masked copy in sync, as the app does
                    sets["anonymized_contact"] = mask_contact(new)
            else:
                sets = {"diagnosis": security.encrypt(rng.choice(DIAGNOSES))}
            if p["anon"] is None or when > p["anon"]:  # updated_at = latest change
                sets.update(updated_at=iso(when), updated_by=clerk["user_id"])
            conn.execute(
                f"UPDATE patients SET {', '.join(f'{k} = ?' for k in sets)} WHERE patient_id = ?",
                (*sets.values(), p["id"]),
            )
            events.append((when, clerk["user_id"], clerk["role"], "update",
                           f"Updated patient_id {p['id']}: fields {field}"))

        # ---- write the hash-chained log in time order ----
        prev = GENESIS_HASH
        for ts, uid, role, action, details in sorted(
            (e for e in events if e[0] <= now), key=lambda e: e[0]
        ):
            stamp = iso(ts)
            entry = compute_entry_hash(prev, uid, role, action, stamp, details)
            conn.execute(
                "INSERT INTO logs (user_id, role, action, timestamp, details, prev_hash, entry_hash) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (uid, role, action, stamp, details, prev, entry),
            )
            prev = entry


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--patients", type=int, default=15)
    parser.add_argument("--days", type=int, default=1,
                        help="calendar days of activity history, including today")
    parser.add_argument("--seed", type=int, default=None, help="random seed for repeatable data")
    args = parser.parse_args()
    if args.patients < 12:
        parser.error("--patients must be at least 12")
    if args.days < 1:
        parser.error("--days must be at least 1")

    reset_files()
    build(args.patients, args.days, args.seed)

    with connect() as conn:
        counts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                  for t in ("users", "patients", "logs")}
        pending = conn.execute(
            "SELECT COUNT(*) FROM patients WHERE anonymized_name IS NULL").fetchone()[0]
    chain = verify_chain()
    print(f"Database reset at {config.DB_PATH}")
    print(f"  users: {counts['users']}  patients: {counts['patients']} "
          f"({pending} pending anonymization)  log entries: {counts['logs']}")
    print(f"  audit chain valid: {chain.valid} ({chain.entries_checked} entries)")
    print("  logins: " + ", ".join(f"{u} / {p}" for u, p, _ in USERS))


if __name__ == "__main__":
    main()
