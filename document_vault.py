"""Local claim-document evidence vault for ClaimShield-A demonstration use.

Files are stored under data/claim_documents. Metadata and SHA-256 hashes are
stored in SQLite. Uploading does not mean a document is authentic or verified.
"""
import hashlib
import mimetypes
import re
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "claimshield.db"
VAULT_DIR = PROJECT_ROOT / "data" / "claim_documents"
MAX_FILE_SIZE = 15 * 1024 * 1024
ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}
ALLOWED_REVIEW_STATUSES = {"PENDING_REVIEW", "VERIFIED", "REJECTED"}


def _connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def initialize_document_vault():
    with _connection() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS claim_documents (
            document_id TEXT PRIMARY KEY,
            claim_id TEXT NOT NULL,
            document_type TEXT NOT NULL,
            original_filename TEXT NOT NULL,
            stored_filename TEXT NOT NULL,
            relative_path TEXT NOT NULL,
            content_type TEXT,
            file_size INTEGER NOT NULL,
            sha256 TEXT NOT NULL,
            review_status TEXT NOT NULL DEFAULT 'PENDING_REVIEW',
            reviewer_note TEXT,
            created_at TEXT NOT NULL,
            reviewed_at TEXT,
            UNIQUE(claim_id, sha256)
        )""")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_claim_documents_claim ON claim_documents(claim_id, created_at)")


def _claim_exists(claim_id):
    # Import lazily to avoid circular imports.
    from tools.claim_database import get_claim
    return get_claim(claim_id) is not None


def store_claim_document(claim_id, document_type, original_filename, content, content_type=None):
    initialize_document_vault()
    claim_id = str(claim_id or "").strip()
    document_type = str(document_type or "").strip()
    original_filename = str(original_filename or "").strip()
    if not claim_id or not document_type or not original_filename:
        raise ValueError("Claim ID, document type and filename are required.")
    if not _claim_exists(claim_id):
        raise ValueError("Claim ID does not exist.")
    if not isinstance(content, (bytes, bytearray)) or not content:
        raise ValueError("The uploaded file is empty or invalid.")
    if len(content) > MAX_FILE_SIZE:
        raise ValueError("File exceeds the 15 MB upload limit.")
    suffix = Path(original_filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise ValueError("Only PDF, JPG, JPEG and PNG files are allowed.")

    digest = hashlib.sha256(content).hexdigest()
    document_id = "DOC-" + uuid.uuid4().hex[:12].upper()
    safe_suffix = suffix
    stored_filename = document_id + safe_suffix
    claim_folder = VAULT_DIR / re.sub(r"[^A-Za-z0-9_-]", "_", claim_id)
    claim_folder.mkdir(parents=True, exist_ok=True)
    destination = claim_folder / stored_filename
    relative_path = destination.relative_to(PROJECT_ROOT).as_posix()

    with _connection() as conn:
        duplicate = conn.execute(
            "SELECT document_id FROM claim_documents WHERE claim_id = ? AND sha256 = ?",
            (claim_id, digest)
        ).fetchone()
        if duplicate:
            raise ValueError(f"This exact file is already stored for the claim ({duplicate['document_id']}).")
        # Write only after duplicate check; metadata insert follows successful write.
        destination.write_bytes(bytes(content))
        try:
            conn.execute("""INSERT INTO claim_documents (
                document_id, claim_id, document_type, original_filename,
                stored_filename, relative_path, content_type, file_size,
                sha256, review_status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING_REVIEW', ?)""", (
                document_id, claim_id, document_type, Path(original_filename).name,
                stored_filename, relative_path,
                content_type or mimetypes.guess_type(original_filename)[0],
                len(content), digest, datetime.now().isoformat(timespec="seconds")
            ))
        except Exception:
            destination.unlink(missing_ok=True)
            raise

    from tools.claim_database import record_lifecycle_event
    record_lifecycle_event("claim", claim_id, "DOCUMENT_UPLOADED", document_id)
    return get_claim_document(document_id)


def get_claim_document(document_id):
    initialize_document_vault()
    with _connection() as conn:
        row = conn.execute("SELECT * FROM claim_documents WHERE document_id = ?", (document_id,)).fetchone()
    return dict(row) if row else None


def get_claim_documents(claim_id):
    initialize_document_vault()
    with _connection() as conn:
        rows = conn.execute(
            "SELECT * FROM claim_documents WHERE claim_id = ? ORDER BY created_at DESC",
            (claim_id,)
        ).fetchall()
    return [dict(row) for row in rows]


def verify_document_integrity(document_id):
    record = get_claim_document(document_id)
    if not record:
        return {"exists": False, "intact": False, "message": "Document record not found."}
    path = PROJECT_ROOT / record["relative_path"]
    if not path.is_file():
        return {"exists": False, "intact": False, "message": "Stored file is missing."}
    actual_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    intact = actual_hash == record["sha256"]
    return {
        "exists": True,
        "intact": intact,
        "message": "SHA-256 matches." if intact else "SHA-256 mismatch: file may have changed.",
        "actual_sha256": actual_hash
    }


def set_document_review_status(document_id, status, reviewer_note):
    initialize_document_vault()
    status = str(status or "").upper()
    reviewer_note = str(reviewer_note or "").strip()
    if status not in ALLOWED_REVIEW_STATUSES - {"PENDING_REVIEW"}:
        raise ValueError("Review status must be VERIFIED or REJECTED.")
    if not reviewer_note:
        raise ValueError("A reviewer note is required.")
    record = get_claim_document(document_id)
    if not record:
        raise ValueError("Document record not found.")
    if status == "VERIFIED":
        integrity = verify_document_integrity(document_id)
        if not integrity["intact"]:
            raise ValueError("Cannot verify a missing or modified file.")
    reviewed_at = datetime.now().isoformat(timespec="seconds")
    with _connection() as conn:
        conn.execute("""UPDATE claim_documents
            SET review_status = ?, reviewer_note = ?, reviewed_at = ?
            WHERE document_id = ?""", (status, reviewer_note, reviewed_at, document_id))
    from tools.claim_database import record_lifecycle_event
    record_lifecycle_event(
        "claim", record["claim_id"], "DOCUMENT_" + status,
        f"{document_id}: {reviewer_note}"
    )
    return get_claim_document(document_id)


def get_claim_documents_for_owner(claim_id, owner_user_id):
    """Return claim documents only if the claim belongs to this customer."""
    from tools.claim_database import get_claim_for_owner
    if not get_claim_for_owner(claim_id, owner_user_id):
        return []
    return get_claim_documents(claim_id)


def store_claim_document_for_owner(
    claim_id, owner_user_id, document_type, original_filename, content, content_type=None
):
    """Store evidence only against a claim owned by the authenticated customer."""
    from tools.claim_database import get_claim_for_owner
    if not get_claim_for_owner(claim_id, owner_user_id):
        raise ValueError("Claim not found or not accessible for this account.")
    return store_claim_document(
        claim_id, document_type, original_filename, content, content_type
    )
