import sqlite3
import uuid
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "claimshield.db"


def process_settlement(assessment, claim_id=None):
    """Create a clearly labelled simulated settlement and persist it when claim_id is supplied."""
    status = assessment.get("status")
    if status not in {"APPROVED", "PARTIAL"}:
        return {"settlement_status": "NOT_ELIGIBLE", "message": "Settlement cannot proceed because the claim is not approved."}

    bill_amount = float(assessment.get("bill_amount") or 0)
    insurer_payable = float(assessment.get("estimated_payable") or 0)
    if bill_amount <= 0 or insurer_payable < 0 or insurer_payable > bill_amount:
        raise ValueError("Invalid bill or settlement amount.")

    receipt = {
        "settlement_id": "STL-" + uuid.uuid4().hex[:10].upper(),
        "settlement_status": "SIMULATED_SUCCESS",
        "settlement_reference": "CS-" + uuid.uuid4().hex[:12].upper(),
        "claim_id": claim_id,
        "claim_status": status,
        "total_bill": round(bill_amount, 2),
        "insurer_payable": round(insurer_payable, 2),
        "patient_payable": round(bill_amount - insurer_payable, 2),
        "payment_mode": "Simulated Bank Transfer",
        "is_simulated": True,
        "created_at": datetime.now().isoformat(timespec="seconds")
    }

    if claim_id:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(DB_PATH, timeout=30) as conn:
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
                created_at TEXT NOT NULL
            )""")
            conn.execute("""INSERT INTO settlement_records (
                settlement_id, claim_id, settlement_reference, settlement_status,
                total_bill, insurer_payable, patient_payable, payment_mode,
                is_simulated, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", (
                receipt["settlement_id"], claim_id, receipt["settlement_reference"],
                receipt["settlement_status"], receipt["total_bill"],
                receipt["insurer_payable"], receipt["patient_payable"],
                receipt["payment_mode"], 1, receipt["created_at"]
            ))
    return receipt


def get_settlement(claim_id):
    if not DB_PATH.exists():
        return None
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM settlement_records WHERE claim_id = ?", (claim_id,)).fetchone()
    if not row:
        return None
    result = dict(row)
    result["is_simulated"] = bool(result["is_simulated"])
    return result


def get_settlement_for_owner(claim_id, owner_user_id):
    """Return settlement only when its claim belongs to the authenticated user."""
    if not DB_PATH.exists():
        return None
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("""
            SELECT s.*
            FROM settlement_records AS s
            INNER JOIN claims AS c ON c.claim_id = s.claim_id
            WHERE s.claim_id = ? AND c.owner_user_id = ?
        """, (claim_id, owner_user_id)).fetchone()
    if not row:
        return None
    result = dict(row)
    result["is_simulated"] = bool(result["is_simulated"])
    return result


def create_pending_settlement(assessment, claim_id):
    """Persist a settlement proposal. It is NOT a payment and requires human approval."""
    from .claim_database import initialize_database, get_connection, record_lifecycle_event
    from datetime import datetime
    import uuid
    if assessment.get("status") not in {"APPROVED", "PARTIAL"}:
        raise ValueError("Only approved or partially approved assessments can be proposed for settlement.")
    bill = float(assessment.get("bill_amount") or 0)
    payable = float(assessment.get("estimated_payable") or 0)
    if bill <= 0 or payable < 0 or payable > bill:
        raise ValueError("Invalid proposed settlement amounts.")
    initialize_database()
    existing = get_settlement(claim_id)
    if existing:
        return existing
    now = datetime.now().isoformat(timespec="seconds")
    row = {"settlement_id": "STL-" + uuid.uuid4().hex[:10].upper(),
           "claim_id": claim_id, "settlement_reference": "CS-" + uuid.uuid4().hex[:12].upper(),
           "settlement_status": "PENDING_HUMAN_APPROVAL", "total_bill": round(bill,2),
           "insurer_payable": round(payable,2), "patient_payable": round(bill-payable,2),
           "payment_mode": "Simulated Bank Transfer", "is_simulated": True, "created_at": now}
    with get_connection() as conn:
        conn.execute("""INSERT INTO settlement_records
        (settlement_id, claim_id, settlement_reference, settlement_status, total_bill,
         insurer_payable, patient_payable, payment_mode, is_simulated, created_at)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
         (row["settlement_id"], claim_id, row["settlement_reference"], row["settlement_status"],
          row["total_bill"], row["insurer_payable"], row["patient_payable"], row["payment_mode"], 1, now))
    record_lifecycle_event("claim", claim_id, "SETTLEMENT_PENDING_APPROVAL", row["settlement_reference"])
    return row


def approve_simulated_settlement(claim_id, reviewer_id, note=""):
    """Human-gated simulation: marks proposal approved; no real money is transferred."""
    from .claim_database import initialize_database, get_connection, get_claim, record_lifecycle_event
    from datetime import datetime
    if not reviewer_id:
        raise ValueError("Reviewer identity is required.")
    initialize_database()
    claim = get_claim(claim_id)
    if not claim or claim.get("claim_status") not in {"APPROVED", "PARTIAL"}:
        raise ValueError("Claim must have an APPROVED or PARTIAL assessment before settlement approval.")
    with get_connection() as conn:
        cur = conn.execute("""UPDATE settlement_records SET settlement_status='SIMULATED_SUCCESS'
            WHERE claim_id=? AND settlement_status='PENDING_HUMAN_APPROVAL'""", (claim_id,))
        if cur.rowcount != 1:
            raise ValueError("No pending settlement proposal exists, or it was already processed.")
    record_lifecycle_event("claim", claim_id, "SETTLEMENT_HUMAN_APPROVED", f"Reviewer: {reviewer_id}; {note}")
    return get_settlement(claim_id)
