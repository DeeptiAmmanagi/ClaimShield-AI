import sqlite3
import uuid
from pathlib import Path
from datetime import datetime, date

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "claimshield.db"

CLAIM_STATUSES = [
    "CLAIM_SUBMITTED",
    "UNDER_REVIEW",
    "QUERY_RAISED",
    "DOCUMENTS_SUBMITTED",
    "APPROVED",
    "PARTIALLY_APPROVED",
    "REJECTED",
    "SETTLEMENT_INITIATED",
    "SETTLED",
    "CLOSED"
]


def initialize_tracker():

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS claim_tracking_events (
                event_id TEXT PRIMARY KEY,
                claim_id TEXT NOT NULL,
                status TEXT NOT NULL,
                notes TEXT,
                follow_up_date TEXT,
                created_at TEXT NOT NULL
            )
        """)


def add_claim_update(claim_id, status, notes="", follow_up_date=None):

    initialize_tracker()

    if status not in CLAIM_STATUSES:
        raise ValueError("Invalid claim status.")

    event_id = "EVT-" + uuid.uuid4().hex[:8].upper()

    follow_up_value = (
        follow_up_date.isoformat()
        if follow_up_date else None
    )

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            INSERT INTO claim_tracking_events (
                event_id,
                claim_id,
                status,
                notes,
                follow_up_date,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            event_id,
            claim_id,
            status,
            notes.strip(),
            follow_up_value,
            datetime.now().isoformat(timespec="seconds")
        ))

    return event_id


def get_claim_timeline(claim_id):

    initialize_tracker()

    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row

        rows = conn.execute("""
            SELECT *
            FROM claim_tracking_events
            WHERE claim_id = ?
            ORDER BY created_at DESC
        """, (claim_id,)).fetchall()

    return [dict(row) for row in rows]


def get_all_followups():

    initialize_tracker()

    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row

        rows = conn.execute("""
            SELECT *
            FROM claim_tracking_events
            WHERE follow_up_date IS NOT NULL
              AND status NOT IN ('SETTLED', 'CLOSED')
            ORDER BY follow_up_date ASC
        """).fetchall()

    return [dict(row) for row in rows]


def get_latest_claim_status(claim_id):

    timeline = get_claim_timeline(claim_id)

    if not timeline:
        return None

    return timeline[0]["status"]

def get_claim_timeline_for_owner(claim_id, owner_user_id):
    """Return timeline only if the claim belongs to the authenticated user."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("""
            SELECT t.*
            FROM claim_tracking_events AS t
            INNER JOIN claims AS c ON c.claim_id = t.claim_id
            WHERE t.claim_id = ? AND c.owner_user_id = ?
            ORDER BY t.created_at DESC
        """, (claim_id, owner_user_id)).fetchall()
    return [dict(row) for row in rows]
