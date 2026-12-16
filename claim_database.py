import json
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "claimshield.db"


def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def safe_json_loads(value, default=None):
    if not value:
        return [] if default is None else default
    if isinstance(value, bytes):
        value = value.decode("utf-8-sig")
    if isinstance(value, str):
        value = value.lstrip("\ufeff")
    return json.loads(value)


def _add_column_if_missing(conn, table, column, definition):
    existing = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
    if column not in existing:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def initialize_database():
    """Create core tables and safely upgrade older ClaimShield databases."""
    with get_connection() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS claims (
            claim_id TEXT PRIMARY KEY,
            patient_name TEXT,
            hospital_name TEXT,
            treatment TEXT,
            bill_amount REAL,
            claim_status TEXT,
            rejection_reason TEXT,
            created_at TEXT
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS applications (
            application_id TEXT PRIMARY KEY,
            applicant_name TEXT NOT NULL,
            age INTEGER NOT NULL,
            email TEXT,
            policy_type TEXT NOT NULL,
            sum_insured REAL NOT NULL,
            declared_conditions TEXT,
            medical_history TEXT,
            smoking_status TEXT,
            application_status TEXT,
            underwriting_notes TEXT,
            created_at TEXT
        )""")
        # Backward-compatible relationship fields; existing records are retained.
        _add_column_if_missing(conn, "applications", "owner_user_id", "TEXT")
        _add_column_if_missing(conn, "claims", "application_id", "TEXT")
        _add_column_if_missing(conn, "claims", "policy_id", "TEXT")
        _add_column_if_missing(conn, "claims", "preauth_id", "TEXT")
        _add_column_if_missing(conn, "claims", "owner_user_id", "TEXT")
        _add_column_if_missing(conn, "claims", "eligible_amount", "REAL")
        _add_column_if_missing(conn, "claims", "copay_amount", "REAL")
        _add_column_if_missing(conn, "claims", "estimated_payable", "REAL")
        _add_column_if_missing(conn, "claims", "updated_at", "TEXT")
        conn.execute("""CREATE TABLE IF NOT EXISTS settlement_records (
            settlement_id TEXT PRIMARY KEY,
            claim_id TEXT NOT NULL UNIQUE,
            settlement_reference TEXT NOT NULL UNIQUE,
            settlement_status TEXT NOT NULL,
            total_bill REAL NOT NULL,
            insurer_payable REAL NOT NULL,
            patient_payable REAL NOT NULL,
            payment_mode TEXT NOT NULL,
            is_simulated INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            FOREIGN KEY (claim_id) REFERENCES claims(claim_id)
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS lifecycle_events (
            event_id TEXT PRIMARY KEY,
            entity_type TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            event_type TEXT NOT NULL,
            details TEXT,
            created_at TEXT NOT NULL
        )""")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_claims_policy_id ON claims(policy_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_claims_application_id ON claims(application_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_lifecycle_entity ON lifecycle_events(entity_type, entity_id, created_at)")


def record_lifecycle_event(entity_type, entity_id, event_type, details=""):
    initialize_database()
    event_id = "EVT-" + uuid.uuid4().hex[:10].upper()
    with get_connection() as conn:
        conn.execute("""INSERT INTO lifecycle_events
            (event_id, entity_type, entity_id, event_type, details, created_at)
            VALUES (?, ?, ?, ?, ?, ?)""",
            (event_id, entity_type, entity_id, event_type, details,
             datetime.now().isoformat(timespec="seconds")))
    return event_id


def get_lifecycle_events(entity_type, entity_id):
    initialize_database()
    with get_connection() as conn:
        rows = conn.execute("""SELECT * FROM lifecycle_events
            WHERE entity_type = ? AND entity_id = ? ORDER BY created_at DESC""",
            (entity_type, entity_id)).fetchall()
    return [dict(row) for row in rows]


def save_claim(assessment, application_id=None, policy_id=None, preauth_id=None, owner_user_id=None):
    initialize_database()
    claim_id = "CS-" + uuid.uuid4().hex[:8].upper()
    now = datetime.now().isoformat(timespec="seconds")
    with get_connection() as conn:
        conn.execute("""INSERT INTO claims (
            claim_id, patient_name, hospital_name, treatment, bill_amount,
            claim_status, rejection_reason, created_at, application_id,
            policy_id, preauth_id, eligible_amount, copay_amount,
            estimated_payable, updated_at, owner_user_id
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", (
            claim_id, assessment.get("patient_name"), assessment.get("hospital_name"),
            assessment.get("treatment"), assessment.get("bill_amount"),
            assessment.get("status"), assessment.get("reason"), now,
            application_id, policy_id, preauth_id,
            assessment.get("eligible_amount"), assessment.get("copay_amount"),
            assessment.get("estimated_payable"), now, owner_user_id
        ))
    record_lifecycle_event("claim", claim_id, "CLAIM_CREATED", assessment.get("status", ""))
    return claim_id


def get_claim(claim_id):
    initialize_database()
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM claims WHERE claim_id = ?", (claim_id,)).fetchone()
    return dict(row) if row else None


def get_all_claims():
    initialize_database()
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM claims ORDER BY created_at DESC").fetchall()
    return [dict(row) for row in rows]


def save_application(application, owner_user_id=None):
    initialize_database()
    application_id = "APP-" + uuid.uuid4().hex[:8].upper()
    with get_connection() as conn:
        conn.execute("""INSERT INTO applications (
            application_id, applicant_name, age, email, policy_type, sum_insured,
            declared_conditions, medical_history, smoking_status,
            application_status, underwriting_notes, created_at, owner_user_id
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", (
            application_id, application.get("applicant_name"), application.get("age"),
            application.get("email"), application.get("policy_type"),
            application.get("sum_insured"),
            json.dumps(application.get("declared_conditions", [])),
            application.get("medical_history"), application.get("smoking_status"),
            "SUBMITTED", None, datetime.now().isoformat(timespec="seconds"),
            owner_user_id
        ))
    record_lifecycle_event("application", application_id, "APPLICATION_SUBMITTED")
    return application_id


def get_application(application_id):
    initialize_database()
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM applications WHERE application_id = ?", (application_id,)).fetchone()
    if not row:
        return None
    result = dict(row)
    result["declared_conditions"] = safe_json_loads(result.get("declared_conditions"), [])
    return result


def get_all_applications():
    initialize_database()
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM applications ORDER BY created_at DESC").fetchall()
    results = []
    for row in rows:
        item = dict(row)
        item["declared_conditions"] = safe_json_loads(item.get("declared_conditions"), [])
        results.append(item)
    return results


def update_application_status(application_id, status, underwriting_notes=None):
    initialize_database()
    with get_connection() as conn:
        cursor = conn.execute("""UPDATE applications
            SET application_status = ?, underwriting_notes = ?
            WHERE application_id = ?""", (status, underwriting_notes, application_id))
        updated = cursor.rowcount > 0
    if updated:
        record_lifecycle_event("application", application_id, "STATUS_CHANGED", status)
    return updated


def get_application_for_owner(application_id, owner_user_id):
    """Fetch an application only if it belongs to the authenticated user."""
    initialize_database()

    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT *
            FROM applications
            WHERE application_id = ?
            AND owner_user_id = ?
            """,
            (application_id, owner_user_id)
        ).fetchone()

    if row is None:
        return None

    result = dict(row)
    result["declared_conditions"] = safe_json_loads(
        result.get("declared_conditions"), []
    )

    return result


def get_applications_for_owner(owner_user_id):
    """List only applications owned by the authenticated user."""
    initialize_database()
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM applications WHERE owner_user_id = ? ORDER BY created_at DESC",
            (owner_user_id,)
        ).fetchall()
    results = []
    for row in rows:
        item = dict(row)
        item["declared_conditions"] = safe_json_loads(item.get("declared_conditions"), [])
        results.append(item)
    return results


def get_claim_for_owner(claim_id, owner_user_id):
    """Return a claim only when it belongs to the authenticated customer."""
    initialize_database()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM claims WHERE claim_id = ? AND owner_user_id = ?",
            (claim_id, owner_user_id)
        ).fetchone()
    return dict(row) if row else None


def get_claims_for_owner(owner_user_id):
    """List claims belonging only to the authenticated customer."""
    initialize_database()
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM claims WHERE owner_user_id = ? ORDER BY created_at DESC",
            (owner_user_id,)
        ).fetchall()
    return [dict(row) for row in rows]
