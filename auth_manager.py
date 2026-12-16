"""Local authentication foundation for ClaimShield-A.

Passwords are stored as PBKDF2-HMAC-SHA256 hashes with per-user salts.
This module is a foundation for a pilot; production deployment still needs
TLS, CSRF/session hardening, rate limiting, secrets management and review.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from .claim_database import get_connection

ITERATIONS = 310_000
VALID_ROLES = {"admin", "underwriter", "claims_officer", "customer"}
ROLE_PERMISSIONS = {
    "admin": {"*"},
    "underwriter": {"applications.read", "underwriting.review", "policies.read"},
    "claims_officer": {"claims.read", "claims.assess", "documents.review", "grievances.manage", "settlements.review"},
    "customer": {"own_application.read", "own_claim.read", "own_documents.upload", "own_grievance.create"},
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def initialize_auth_tables() -> None:
    with get_connection() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS users (
            user_id TEXT PRIMARY KEY,
            email TEXT NOT NULL UNIQUE COLLATE NOCASE,
            full_name TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            password_salt TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('admin','underwriter','claims_officer','customer')),
            is_active INTEGER NOT NULL DEFAULT 1,
            failed_attempts INTEGER NOT NULL DEFAULT 0,
            locked_until TEXT,
            created_at TEXT NOT NULL,
            last_login_at TEXT
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS security_audit_log (
            event_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT,
            email TEXT,
            event_type TEXT NOT NULL,
            detail TEXT,
            created_at TEXT NOT NULL
        )""")


def user_count() -> int:
    with get_connection() as conn:
        return int(conn.execute("SELECT COUNT(*) FROM users").fetchone()[0])


def _audit(conn, user_id, email, event_type, detail=""):
    conn.execute("INSERT INTO security_audit_log(user_id,email,event_type,detail,created_at) VALUES(?,?,?,?,?)",
                 (user_id, email, event_type, detail[:500], _now()))


def create_user(email: str, full_name: str, password: str, role: str, actor_user_id: Optional[str] = None) -> dict:
    email = (email or "").strip().lower()
    full_name = (full_name or "").strip()
    if "@" not in email or len(email) > 254:
        raise ValueError("Enter a valid email address.")
    if not full_name:
        raise ValueError("Full name is required.")
    if role not in VALID_ROLES:
        raise ValueError("Invalid user role.")
    if len(password or "") < 12:
        raise ValueError("Password must contain at least 12 characters.")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)
    user_id = "USR-" + secrets.token_hex(6).upper()
    with get_connection() as conn:
        conn.execute("INSERT INTO users(user_id,email,full_name,password_hash,password_salt,role,created_at) VALUES(?,?,?,?,?,?,?)",
                     (user_id, email, full_name, digest.hex(), salt.hex(), role, _now()))
        _audit(conn, actor_user_id or user_id, email, "USER_CREATED", f"role={role}")
    return {"user_id": user_id, "email": email, "full_name": full_name, "role": role}


def authenticate(email: str, password: str) -> Optional[dict]:
    email = (email or "").strip().lower()
    with get_connection() as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if not row:
            _audit(conn, None, email, "LOGIN_FAILED", "unknown account")
            return None
        user = dict(row)
        if not user["is_active"]:
            _audit(conn, user["user_id"], email, "LOGIN_BLOCKED", "inactive account")
            return None
        if user["locked_until"] and user["locked_until"] > _now():
            _audit(conn, user["user_id"], email, "LOGIN_BLOCKED", "temporary lockout")
            return None
        salt = bytes.fromhex(user["password_salt"])
        candidate = hashlib.pbkdf2_hmac("sha256", (password or "").encode("utf-8"), salt, ITERATIONS).hex()
        if not hmac.compare_digest(candidate, user["password_hash"]):
            attempts = int(user["failed_attempts"]) + 1
            locked_until = None
            if attempts >= 5:
                from datetime import timedelta
                locked_until = (datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat(timespec="seconds")
                attempts = 0
            conn.execute("UPDATE users SET failed_attempts=?, locked_until=? WHERE user_id=?",
                         (attempts, locked_until, user["user_id"]))
            _audit(conn, user["user_id"], email, "LOGIN_FAILED", "invalid password")
            return None
        conn.execute("UPDATE users SET failed_attempts=0, locked_until=NULL, last_login_at=? WHERE user_id=?",
                     (_now(), user["user_id"]))
        _audit(conn, user["user_id"], email, "LOGIN_SUCCEEDED")
        return {"user_id": user["user_id"], "email": email, "full_name": user["full_name"], "role": user["role"]}


def has_permission(role: str, permission: str) -> bool:
    permissions = ROLE_PERMISSIONS.get(role, set())
    return "*" in permissions or permission in permissions


def list_users() -> list[dict]:
    with get_connection() as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT user_id,email,full_name,role,is_active,created_at,last_login_at FROM users ORDER BY created_at DESC").fetchall()
        return [dict(row) for row in rows]


def set_user_active(user_id: str, active: bool, actor_user_id: str) -> bool:
    with get_connection() as conn:
        cur = conn.execute("UPDATE users SET is_active=? WHERE user_id=?", (1 if active else 0, user_id))
        if cur.rowcount:
            _audit(conn, actor_user_id, None, "USER_ACTIVATED" if active else "USER_DEACTIVATED", user_id)
        return cur.rowcount == 1


# Role-based navigation policy. Deny by default.
# Customer record pages remain unavailable until record ownership is enforced.
ROLE_SECTIONS = {
    "admin": set(range(1, 12)),
    "underwriter": {1, 2, 3, 4, 6},
    "claims_officer": {4, 5, 7, 8, 10, 11},
    "customer": {1, 2, 5, 6, 8, 10},
}


def can_access_section(role: str, section_id: int) -> bool:
    """Return whether a role may open a specific application section."""
    return section_id in ROLE_SECTIONS.get(role, set())
