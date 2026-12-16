import sqlite3
import uuid
from pathlib import Path
from datetime import datetime
from tools.policy_issuer import get_policy
from tools.policy_reader import load_policy
from tools.coverage_checker import check_waiting_period

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "claimshield.db"


def initialize_preauthorization_table():

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS preauthorizations (
                preauth_id TEXT PRIMARY KEY,
                policy_id TEXT NOT NULL,
                patient_name TEXT NOT NULL,
                hospital_name TEXT NOT NULL,
                diagnosis TEXT,
                admission_date TEXT NOT NULL,
                estimated_expense REAL NOT NULL,
                condition_type TEXT NOT NULL,
                status TEXT NOT NULL,
                eligible_amount REAL,
                copay_amount REAL,
                estimated_payable REAL,
                reason TEXT,
                created_at TEXT NOT NULL,
                owner_user_id TEXT
            )
        """)
        columns = {
            row[1] for row in conn.execute("PRAGMA table_info(preauthorizations)")
        }
        if "owner_user_id" not in columns:
            conn.execute(
                "ALTER TABLE preauthorizations ADD COLUMN owner_user_id TEXT"
            )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_preauth_owner "
            "ON preauthorizations(owner_user_id)"
        )


def evaluate_preauthorization(
    policy_record,
    policy_terms,
    admission_date,
    estimated_expense,
    condition_type
):
    """
    Preliminary demonstration calculation.
    This does not represent an insurer's actual cashless decision.
    """

    start_date = datetime.strptime(
        policy_record["start_date"], "%Y-%m-%d"
    ).date()

    end_date = datetime.strptime(
        policy_record["end_date"], "%Y-%m-%d"
    ).date()

    if admission_date < start_date or admission_date > end_date:
        return {
            "status": "REJECTED",
            "eligible_amount": 0,
            "copay_amount": 0,
            "estimated_payable": 0,
            "reason": "Admission date is outside the policy period."
        }

    if estimated_expense <= 0:
        raise ValueError("Estimated expense must be greater than zero.")

    waiting_result = check_waiting_period(
        policy_terms,
        policy_record["start_date"],
        admission_date.isoformat(),
        condition_type
    )

    if not waiting_result.get("eligible", False):
        return {
            "status": "REJECTED",
            "eligible_amount": 0,
            "copay_amount": 0,
            "estimated_payable": 0,
            "reason": waiting_result.get(
                "reason",
                "Applicable waiting period has not expired."
            )
        }

    sum_insured = float(policy_record["sum_insured"])

    eligible_amount = min(estimated_expense, sum_insured)

    copay_percentage = float(
        policy_terms.get(
            "copay_percentage",
            policy_terms.get("co_pay_percentage", 0)
    )
)

    copay_amount = eligible_amount * copay_percentage / 100

    estimated_payable = eligible_amount - copay_amount

    if estimated_payable < estimated_expense:
        status = "PARTIAL"
        reason = (
            "Preliminary partial eligibility based on the sum insured "
            "and applicable co-payment."
        )
    else:
        status = "APPROVED"
        reason = (
            "Preliminary eligibility under the selected policy rules. "
            "Hospital and insurer verification is still required."
        )

    return {
        "status": status,
        "eligible_amount": round(eligible_amount, 2),
        "copay_amount": round(copay_amount, 2),
        "estimated_payable": round(estimated_payable, 2),
        "reason": reason
    }


def submit_preauthorization(
    policy_id,
    patient_name,
    hospital_name,
    diagnosis,
    admission_date,
    estimated_expense,
    condition_type,
    owner_user_id=None
):

    initialize_preauthorization_table()

    policy_record = get_policy(policy_id)

    if not policy_record:
        raise ValueError("Issued policy not found.")

    if policy_record["status"] != "ISSUED_SIMULATED":
        raise ValueError("Policy is not active for this demonstration.")

    # Resolve the real owner through the policy's source application.
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute("""
            SELECT owner_user_id
            FROM applications
            WHERE application_id = ?
        """, (policy_record["application_id"],)).fetchone()

    policy_owner_id = row[0] if row else None

    if owner_user_id is not None and policy_owner_id != owner_user_id:
        raise PermissionError(
            "This policy is not linked to the signed-in customer account."
        )

    policy_terms = load_policy()

    result = evaluate_preauthorization(
        policy_record,
        policy_terms,
        admission_date,
        float(estimated_expense),
        condition_type
    )

    preauth_id = "PRE-" + uuid.uuid4().hex[:8].upper()

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            INSERT INTO preauthorizations (
                preauth_id,
                policy_id,
                patient_name,
                hospital_name,
                diagnosis,
                admission_date,
                estimated_expense,
                condition_type,
                status,
                eligible_amount,
                copay_amount,
                estimated_payable,
                reason,
                created_at,
                owner_user_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            preauth_id,
            policy_id,
            patient_name,
            hospital_name,
            diagnosis,
            admission_date.isoformat(),
            float(estimated_expense),
            condition_type,
            result["status"],
            result["eligible_amount"],
            result["copay_amount"],
            result["estimated_payable"],
            result["reason"],
            datetime.now().isoformat(timespec="seconds"),
            policy_owner_id
        ))

    return {
        "preauth_id": preauth_id,
        "policy_id": policy_id,
        "patient_name": patient_name,
        "hospital_name": hospital_name,
        "diagnosis": diagnosis,
        "admission_date": admission_date.isoformat(),
        "estimated_expense": float(estimated_expense),
        **result
    }


def get_all_preauthorizations():

    initialize_preauthorization_table()

    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row

        rows = conn.execute("""
            SELECT *
            FROM preauthorizations
            ORDER BY created_at DESC
        """).fetchall()

    return [dict(row) for row in rows]


def get_preauthorization(preauth_id):

    initialize_preauthorization_table()

    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row

        row = conn.execute("""
            SELECT *
            FROM preauthorizations
            WHERE preauth_id = ?
        """, (preauth_id,)).fetchone()

    return dict(row) if row else None

def get_preauthorizations_for_owner(owner_user_id):
    """List pre-authorisations only for policies owned by this customer."""
    initialize_preauthorization_table()
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("""
            SELECT p.*
            FROM preauthorizations AS p
            INNER JOIN issued_policies AS ip
                ON ip.policy_id = p.policy_id
            INNER JOIN applications AS a
                ON a.application_id = ip.application_id
            WHERE a.owner_user_id = ?
            ORDER BY p.created_at DESC
        """, (owner_user_id,)).fetchall()
    return [dict(row) for row in rows]


def get_preauthorization_for_owner(preauth_id, owner_user_id):
    """Fetch one pre-authorisation only if its source policy belongs to user."""
    initialize_preauthorization_table()
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("""
            SELECT p.*
            FROM preauthorizations AS p
            INNER JOIN issued_policies AS ip
                ON ip.policy_id = p.policy_id
            INNER JOIN applications AS a
                ON a.application_id = ip.application_id
            WHERE p.preauth_id = ? AND a.owner_user_id = ?
        """, (preauth_id, owner_user_id)).fetchone()
    return dict(row) if row else None
