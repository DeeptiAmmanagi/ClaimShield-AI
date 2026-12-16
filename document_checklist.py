import sqlite3
from pathlib import Path
from datetime import datetime

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "claimshield.db"

COMMON_DOCUMENTS = [
    "Completed claim form",
    "Health insurance policy card or policy details",
    "Patient identity proof",
    "Discharge summary",
    "Final hospital bill",
    "Itemised hospital bill",
    "Prescriptions and medical records",
    "Diagnostic and investigation reports"
]

REIMBURSEMENT_DOCUMENTS = [
    "Original payment receipts",
    "Bank account proof"
]

CASHLESS_DOCUMENTS = [
    "Pre-authorisation request or approval reference",
    "Hospital admission records"
]

ACCIDENT_DOCUMENTS = [
    "FIR or medico-legal certificate, if applicable"
]


def initialize_checklist_table():

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS claim_document_checklists (
                claim_id TEXT NOT NULL,
                document_name TEXT NOT NULL,
                is_available INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (claim_id, document_name)
            )
        """)


def get_required_documents(claim_type, accident=False):

    documents = list(COMMON_DOCUMENTS)

    if claim_type == "Reimbursement":
        documents.extend(REIMBURSEMENT_DOCUMENTS)

    elif claim_type == "Cashless":
        documents.extend(CASHLESS_DOCUMENTS)

    if accident:
        documents.extend(ACCIDENT_DOCUMENTS)

    return documents


def save_checklist(claim_id, document_status):

    initialize_checklist_table()

    now = datetime.now().isoformat(timespec="seconds")

    with sqlite3.connect(DB_PATH) as conn:

        for document_name, is_available in document_status.items():

            conn.execute("""
                INSERT INTO claim_document_checklists (
                    claim_id,
                    document_name,
                    is_available,
                    updated_at
                )
                VALUES (?, ?, ?, ?)
                ON CONFLICT(claim_id, document_name)
                DO UPDATE SET
                    is_available = excluded.is_available,
                    updated_at = excluded.updated_at
            """, (
                claim_id,
                document_name,
                int(bool(is_available)),
                now
            ))


def get_checklist(claim_id):

    initialize_checklist_table()

    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row

        rows = conn.execute("""
            SELECT document_name, is_available, updated_at
            FROM claim_document_checklists
            WHERE claim_id = ?
        """, (claim_id,)).fetchall()

    return {
        row["document_name"]: bool(row["is_available"])
        for row in rows
    }


def validate_checklist(document_status):

    missing = [
        name
        for name, available in document_status.items()
        if not available
    ]

    return {
        "complete": len(missing) == 0,
        "available_count": len(document_status) - len(missing),
        "total_count": len(document_status),
        "missing_documents": missing
    }