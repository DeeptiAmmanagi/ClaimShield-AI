import sqlite3
import json
import uuid
from pathlib import Path
from datetime import datetime
from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm

from tools.claim_database import get_application, update_application_status
from tools.policy_reader import load_policy


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "claimshield.db"


def initialize_policy_table():

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS issued_policies (
                policy_id TEXT PRIMARY KEY,
                application_id TEXT UNIQUE NOT NULL,
                applicant_name TEXT NOT NULL,
                policy_type TEXT,
                sum_insured REAL,
                start_date TEXT,
                end_date TEXT,
                status TEXT,
                created_at TEXT,
                owner_user_id TEXT
            )
        """)

    with sqlite3.connect(DB_PATH) as conn:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(issued_policies)")}
        if "owner_user_id" not in columns:
            conn.execute("ALTER TABLE issued_policies ADD COLUMN owner_user_id TEXT")
        if "policy_terms_json" not in columns:
            conn.execute("ALTER TABLE issued_policies ADD COLUMN policy_terms_json TEXT")
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_issued_policies_owner "
            "ON issued_policies(owner_user_id)"
        )
        # Backfill older demo policies with the configured synthetic policy terms.
        # This is a demo migration, not proof of historical insurer wording.
        rows = conn.execute("SELECT policy_id, sum_insured FROM issued_policies WHERE policy_terms_json IS NULL OR policy_terms_json = ''").fetchall()
        if rows:
            try:
                base_terms = load_policy()
                for policy_row in rows:
                    snapshot = dict(base_terms)
                    snapshot["sum_insured"] = float(policy_row[1] or snapshot.get("sum_insured", 0))
                    conn.execute("UPDATE issued_policies SET policy_terms_json = ? WHERE policy_id = ?",
                                 (json.dumps(snapshot, ensure_ascii=False), policy_row[0]))
            except Exception:
                pass


def issue_policy(application_id, start_date, end_date):

    initialize_policy_table()

    application = get_application(application_id)

    if not application:
        raise ValueError("Application ID not found.")

    if application.get("application_status") != "APPROVED_BY_HUMAN":
        raise ValueError(
            "Policy issuance requires explicit human underwriting approval."
        )

    if end_date <= start_date:
        raise ValueError("Policy end date must be after start date.")

    policy_id = "POL-" + uuid.uuid4().hex[:10].upper()
    policy_terms = load_policy()
    policy_terms["sum_insured"] = float(application["sum_insured"])
    policy_terms["policy_type"] = application["policy_type"]

    with sqlite3.connect(DB_PATH) as conn:

        existing = conn.execute(
            "SELECT policy_id FROM issued_policies WHERE application_id = ?",
            (application_id,)
        ).fetchone()

        if existing:
            raise ValueError(
                f"A policy has already been issued: {existing[0]}"
            )

        conn.execute("""
            INSERT INTO issued_policies (
                policy_id,
                application_id,
                applicant_name,
                policy_type,
                sum_insured,
                start_date,
                end_date,
                status,
                created_at,
                owner_user_id, policy_terms_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            policy_id,
            application_id,
            application["applicant_name"],
            application["policy_type"],
            float(application["sum_insured"]),
            start_date.isoformat(),
            end_date.isoformat(),
            "ISSUED_SIMULATED",
            datetime.now().isoformat(timespec="seconds"),
            application.get("owner_user_id"), json.dumps(policy_terms, ensure_ascii=False)
        ))

    update_application_status(
        application_id,
        "POLICY_ISSUED",
        f"Simulated policy issued: {policy_id}"
    )

    return get_policy(policy_id)


def get_policy(policy_id):

    initialize_policy_table()

    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row

        row = conn.execute("""
            SELECT * FROM issued_policies
            WHERE policy_id = ?
        """, (policy_id,)).fetchone()

    if not row:
        return None
    result = dict(row)
    try:
        result["policy_terms"] = json.loads(result.get("policy_terms_json") or "{}")
    except (TypeError, ValueError):
        result["policy_terms"] = {}
    return result


def get_all_policies():

    initialize_policy_table()

    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row

        rows = conn.execute("""
            SELECT * FROM issued_policies
            ORDER BY created_at DESC
        """).fetchall()

    results = []
    for row in rows:
        item = dict(row)
        try:
            item["policy_terms"] = json.loads(item.get("policy_terms_json") or "{}")
        except (TypeError, ValueError):
            item["policy_terms"] = {}
        results.append(item)
    return results


def generate_policy_pdf(policy):

    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=20 * mm,
        leftMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm
    )

    styles = getSampleStyleSheet()
    story = []

    story.append(Paragraph(
        "CLAIMSHIELD-A",
        styles["Title"]
    ))

    story.append(Paragraph(
        "SIMULATED HEALTH INSURANCE POLICY SCHEDULE",
        styles["Heading2"]
    ))

    story.append(Spacer(1, 12))

    story.append(Paragraph(
        "DEMONSTRATION DOCUMENT — NOT A REAL INSURANCE CONTRACT",
        styles["Heading3"]
    ))

    story.append(Spacer(1, 18))

    rows = [
        ["Policy Detail", "Value"],
        ["Policy Number", policy["policy_id"]],
        ["Application Number", policy["application_id"]],
        ["Policyholder", policy["applicant_name"]],
        ["Policy Type", str(policy["policy_type"])],
        ["Sum Insured", f"INR {float(policy['sum_insured']):,.2f}"],
        ["Policy Start Date", policy["start_date"]],
        ["Policy End Date", policy["end_date"]],
        ["Policy Status", policy["status"]]
    ]

    table = Table(rows, colWidths=[55 * mm, 100 * mm])

    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17365D")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("PADDING", (0, 0), (-1, -1), 9),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE")
    ]))

    story.append(table)
    story.append(Spacer(1, 20))

    story.append(Paragraph(
        "This document was generated by ClaimShield-A for demonstration "
        "purposes using synthetic application data. It does not provide "
        "actual insurance coverage, establish a contract with an insurer, "
        "or replace official policy wording. Real insurance terms, benefits, "
        "waiting periods, exclusions and conditions would need to be "
        "provided by the issuing insurer.",
        styles["BodyText"]
    ))

    document.build(story)

    buffer.seek(0)
    return buffer.getvalue()

def get_policies_for_owner(owner_user_id):
    """Return policies whose source application belongs to this user."""
    initialize_policy_table()
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("""
            SELECT p.*
            FROM issued_policies AS p
            INNER JOIN applications AS a
                ON a.application_id = p.application_id
            WHERE a.owner_user_id = ?
            ORDER BY p.created_at DESC
        """, (owner_user_id,)).fetchall()
    results = []
    for row in rows:
        item = dict(row)
        try:
            item["policy_terms"] = json.loads(item.get("policy_terms_json") or "{}")
        except (TypeError, ValueError):
            item["policy_terms"] = {}
        results.append(item)
    return results


def get_policy_for_owner(policy_id, owner_user_id):
    """Fetch a policy only if its source application belongs to this user."""
    initialize_policy_table()
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("""
            SELECT p.*
            FROM issued_policies AS p
            INNER JOIN applications AS a
                ON a.application_id = p.application_id
            WHERE p.policy_id = ? AND a.owner_user_id = ?
        """, (policy_id, owner_user_id)).fetchone()
    if not row:
        return None
    result = dict(row)
    try:
        result["policy_terms"] = json.loads(result.get("policy_terms_json") or "{}")
    except (TypeError, ValueError):
        result["policy_terms"] = {}
    return result
