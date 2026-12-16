
import os
import sqlite3
import uuid
from pathlib import Path
from datetime import datetime

from dotenv import load_dotenv
from crewai import Agent, Task, Crew, Process, LLM


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "claimshield.db"

load_dotenv(PROJECT_ROOT / ".env")

API_KEY = os.getenv("GEMINI_API_KEY")
MODEL = os.getenv("MODEL")


def get_llm():
    if not API_KEY or not MODEL:
        raise ValueError("Gemini configuration missing in .env")

    return LLM(
        model=MODEL,
        api_key=API_KEY,
        temperature=0.2
    )


def initialize_grievance_table():

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS grievances (
                grievance_id TEXT PRIMARY KEY,
                claim_id TEXT NOT NULL,
                complaint TEXT,
                grievance_type TEXT,
                draft TEXT,
                status TEXT,
                created_at TEXT
            )
        """)


def generate_grievance_draft(claim, complaint, grievance_type):

    agent = Agent(
        role="Health Insurance Grievance Specialist",
        goal="Draft clear, factual and professional insurance grievances.",
        backstory=(
            "You help Indian health insurance policyholders communicate "
            "their concerns professionally. You use supplied facts only "
            "and never invent policy clauses or legal rights."
        ),
        llm=get_llm(),
        verbose=True
    )

    task = Task(
        description=f"""
        Prepare a formal health insurance grievance letter.

        CLAIM DETAILS:
        {claim}

        CUSTOMER COMPLAINT:
        {complaint}

        GRIEVANCE TYPE:
        {grievance_type}

        Include:
        1. Subject line.
        2. Claim reference.
        3. Brief factual background.
        4. Customer's concern.
        5. Specific clarification or resolution requested.
        6. List of supporting documents to attach.
        7. Professional closing.

        Rules:
        - Use only the supplied facts.
        - Never invent dates, policy clauses or events.
        - Do not guarantee a favourable outcome.
        - Clearly label this as a draft requiring customer review.
        - Do not claim that the grievance has been sent.
        """,
        expected_output=(
            "A professional, structured grievance letter ready "
            "for customer review."
        ),
        agent=agent
    )

    crew = Crew(
        agents=[agent],
        tasks=[task],
        process=Process.sequential,
        verbose=True
    )

    result = crew.kickoff()

    return str(getattr(result, "raw", result))


def create_grievance(claim, complaint, grievance_type):

    initialize_grievance_table()

    draft = generate_grievance_draft(
        claim,
        complaint,
        grievance_type
    )

    grievance_id = "GRV-" + uuid.uuid4().hex[:8].upper()

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            INSERT INTO grievances (
                grievance_id,
                claim_id,
                complaint,
                grievance_type,
                draft,
                status,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            grievance_id,
            claim["claim_id"],
            complaint,
            grievance_type,
            draft,
            "DRAFT",
            datetime.now().isoformat(timespec="seconds")
        ))

    return {
        "grievance_id": grievance_id,
        "status": "DRAFT",
        "draft": draft
    }


def update_grievance_status(grievance_id, status):

    allowed_statuses = {
        "DRAFT",
        "SUBMITTED_BY_CUSTOMER",
        "INSURER_RESPONSE_RECEIVED",
        "ESCALATION_PREPARED",
        "CLOSED"
    }

    if status not in allowed_statuses:
        raise ValueError("Invalid grievance status.")

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.execute("""
            UPDATE grievances
            SET status = ?
            WHERE grievance_id = ?
        """, (status, grievance_id))

        return cursor.rowcount > 0


def get_grievance(grievance_id):

    initialize_grievance_table()

    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row

        row = conn.execute("""
            SELECT * FROM grievances
            WHERE grievance_id = ?
        """, (grievance_id,)).fetchone()

    return dict(row) if row else None


def get_all_grievances():

    initialize_grievance_table()

    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row

        rows = conn.execute("""
            SELECT * FROM grievances
            ORDER BY created_at DESC
        """).fetchall()

    return [dict(row) for row in rows]


def get_grievance_for_owner(grievance_id, owner_user_id):
    """Fetch a grievance only when its linked claim belongs to this user."""
    initialize_grievance_table()
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("""
            SELECT g.*
            FROM grievances AS g
            INNER JOIN claims AS c ON c.claim_id = g.claim_id
            WHERE g.grievance_id = ? AND c.owner_user_id = ?
        """, (grievance_id, owner_user_id)).fetchone()
    return dict(row) if row else None


def get_grievances_for_owner(owner_user_id):
    """List grievances only for claims belonging to this user."""
    initialize_grievance_table()
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("""
            SELECT g.*
            FROM grievances AS g
            INNER JOIN claims AS c ON c.claim_id = g.claim_id
            WHERE c.owner_user_id = ?
            ORDER BY g.created_at DESC
        """, (owner_user_id,)).fetchall()
    return [dict(row) for row in rows]
