
"""
Database & Authentication Layer for TrustLens.

Supports SQLite for local runs and PostgreSQL for cloud deployments.
"""

from __future__ import annotations

import datetime
import hashlib
import hmac
import os
import re
import sqlite3
from contextlib import contextmanager
from typing import Any, Optional

DB_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "trustlens.db"
)

EMAIL_REGEX = re.compile(
    r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"
)

PBKDF2_ITERATIONS = 120_000


def _get_database_url() -> str:
    """Return PostgreSQL connection URL from environment or Streamlit secrets."""

    url = os.environ.get("DATABASE_URL", "").strip()

    if url:
        return url

    try:
        import streamlit as st

        if "DATABASE_URL" in st.secrets:
            return str(st.secrets["DATABASE_URL"]).strip()

    except Exception:
        pass

    return ""


def get_db_backend_name() -> str:
    """Return the active database backend name."""

    return (
        "PostgreSQL (Cloud)"
        if _get_database_url()
        else "SQLite (Local)"
    )


def _is_postgres() -> bool:
    return bool(_get_database_url())


@contextmanager
def _get_connection():
    """Yield a database connection and ensure clean commit/rollback/close."""

    db_url = _get_database_url()

    if db_url:
        try:
            import psycopg2
            from psycopg2.extras import RealDictCursor

        except ImportError as exc:
            raise RuntimeError(
                "DATABASE_URL is set, but psycopg2-binary is not installed. "
                "Install it with: pip install psycopg2-binary"
            ) from exc

        conn = psycopg2.connect(
            db_url,
            cursor_factory=RealDictCursor
        )

        try:
            yield conn, True
            conn.commit()

        except Exception:
            conn.rollback()
            raise

        finally:
            conn.close()

    else:
        conn = sqlite3.connect(
            DB_FILE,
            check_same_thread=False
        )

        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")

        try:
            yield conn, False
            conn.commit()

        except Exception:
            conn.rollback()
            raise

        finally:
            conn.close()


def _adapt_query(query: str, is_pg: bool) -> str:
    """Convert '?' placeholders to '%s' for PostgreSQL."""

    return query.replace("?", "%s") if is_pg else query


# ============================================================
# DATABASE INITIALIZATION
# ============================================================

def init_db() -> None:
    """
    Safely create users and scan_history tables.

    PostgreSQL advisory transaction lock prevents concurrent
    initialization attempts from creating conflicting objects.
    """

    with _get_connection() as (conn, is_pg):

        cur = conn.cursor()

        if is_pg:

            # Prevent simultaneous PostgreSQL table initialization.
            # The lock is automatically released when the transaction ends.
            cur.execute(
                "SELECT pg_advisory_xact_lock(%s);",
                (741852963,)
            )

            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id SERIAL PRIMARY KEY,
                    full_name TEXT NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    last_login TEXT
                );
                """
            )

            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS scan_history (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL
                        REFERENCES users(id) ON DELETE CASCADE,
                    cert_id TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    media_type TEXT NOT NULL,
                    sha256_hash TEXT NOT NULL,
                    verdict TEXT NOT NULL,
                    confidence_pct DOUBLE PRECISION NOT NULL,
                    ensemble_score DOUBLE PRECISION NOT NULL,
                    model_prob DOUBLE PRECISION NOT NULL,
                    fft_score DOUBLE PRECISION NOT NULL,
                    texture_score DOUBLE PRECISION NOT NULL,
                    region_score DOUBLE PRECISION NOT NULL,
                    device_meta TEXT,
                    location_meta TEXT,
                    created_at TEXT NOT NULL
                );
                """
            )

        else:

            # SQLite database for local development.
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    full_name TEXT NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    last_login TEXT
                );
                """
            )

            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS scan_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    cert_id TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    media_type TEXT NOT NULL,
                    sha256_hash TEXT NOT NULL,
                    verdict TEXT NOT NULL,
                    confidence_pct REAL NOT NULL,
                    ensemble_score REAL NOT NULL,
                    model_prob REAL NOT NULL,
                    fft_score REAL NOT NULL,
                    texture_score REAL NOT NULL,
                    region_score REAL NOT NULL,
                    device_meta TEXT,
                    location_meta TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (user_id)
                        REFERENCES users(id) ON DELETE CASCADE
                );
                """
            )

        cur.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_scan_history_user_id
            ON scan_history(user_id);
            """
        )


# ============================================================
# PASSWORD SECURITY
# ============================================================

def _hash_password(password: str) -> str:
    """Hash password using PBKDF2-HMAC-SHA256 with a random salt."""

    salt = os.urandom(16)

    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS
    )

    return f"{salt.hex()}${dk.hex()}"


def _verify_password(password: str, stored_hash: str) -> bool:
    """Verify password against stored salt and hash."""

    try:
        salt_hex, hash_hex = stored_hash.split("$", 1)

        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)

    except (ValueError, TypeError):
        return False

    candidate = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS
    )

    return hmac.compare_digest(candidate, expected)


def _utc_now_str() -> str:
    """Return current UTC timestamp."""

    return datetime.datetime.now(
        datetime.timezone.utc
    ).strftime("%Y-%m-%d %H:%M:%S UTC")


# ============================================================
# USER REGISTRATION
# ============================================================

def create_user(
    full_name: str,
    email: str,
    password: str
) -> tuple[bool, str]:

    """Register a new user account."""

    clean_name = full_name.strip()
    clean_email = email.strip().lower()

    if len(clean_name) < 2:
        return False, "Full name must be at least 2 characters."

    if not EMAIL_REGEX.match(clean_email):
        return False, "Please enter a valid email address."

    if len(password) < 6:
        return False, "Password must be at least 6 characters long."

    pw_hash = _hash_password(password)
    now_str = _utc_now_str()

    with _get_connection() as (conn, is_pg):

        cur = conn.cursor()

        cur.execute(
            _adapt_query(
                "SELECT id FROM users WHERE email = ?;",
                is_pg
            ),
            (clean_email,)
        )

        if cur.fetchone() is not None:
            return (
                False,
                "An account with this email already exists. Please sign in."
            )

        cur.execute(
            _adapt_query(
                """
                INSERT INTO users (
                    full_name,
                    email,
                    password_hash,
                    created_at,
                    last_login
                )
                VALUES (?, ?, ?, ?, ?);
                """,
                is_pg
            ),
            (
                clean_name,
                clean_email,
                pw_hash,
                now_str,
                None
            )
        )

    return True, "Account created successfully! You can now sign in."


# ============================================================
# USER LOGIN / AUTHENTICATION
# ============================================================

def authenticate_user(
    email: str,
    password: str
) -> tuple[bool, dict[str, Any] | str]:

    """Authenticate user using email and password."""

    clean_email = email.strip().lower()

    if not clean_email or not password:
        return False, "Please enter both email and password."

    with _get_connection() as (conn, is_pg):

        cur = conn.cursor()

        cur.execute(
            _adapt_query(
                """
                SELECT
                    id,
                    full_name,
                    email,
                    password_hash,
                    created_at
                FROM users
                WHERE email = ?;
                """,
                is_pg
            ),
            (clean_email,)
        )

        row = cur.fetchone()

        if row is None:
            return False, "Invalid email or password."

        row_dict = dict(row)

        if not _verify_password(
            password,
            row_dict["password_hash"]
        ):
            return False, "Invalid email or password."

        cur.execute(
            _adapt_query(
                "UPDATE users SET last_login = ? WHERE id = ?;",
                is_pg
            ),
            (
                _utc_now_str(),
                row_dict["id"]
            )
        )

        return True, {
            "id": row_dict["id"],
            "full_name": row_dict["full_name"],
            "email": row_dict["email"],
            "created_at": row_dict["created_at"]
        }


# ============================================================
# UPDATE USER PASSWORD
# ============================================================

def update_user_password(
    user_id: int,
    current_password: str,
    new_password: str
) -> tuple[bool, str]:

    """Allow an authenticated user to change their password."""

    if len(new_password) < 6:
        return False, "New password must be at least 6 characters."

    with _get_connection() as (conn, is_pg):

        cur = conn.cursor()

        cur.execute(
            _adapt_query(
                "SELECT password_hash FROM users WHERE id = ?;",
                is_pg
            ),
            (user_id,)
        )

        row = cur.fetchone()

        if row is None:
            return False, "User account not found."

        if not _verify_password(
            current_password,
            dict(row)["password_hash"]
        ):
            return False, "Current password is incorrect."

        cur.execute(
            _adapt_query(
                "UPDATE users SET password_hash = ? WHERE id = ?;",
                is_pg
            ),
            (
                _hash_password(new_password),
                user_id
            )
        )

    return True, "Password updated successfully."


# ============================================================
# SAVE DEEPFAKE SCAN HISTORY
# ============================================================

def save_scan_record(
    user_id: int,
    record: dict[str, Any]
) -> Optional[int]:

    """Save forensic scan result for the logged-in user."""

    now_str = _utc_now_str()

    with _get_connection() as (conn, is_pg):

        cur = conn.cursor()

        params = (
            user_id,
            str(record.get("cert_id", "")),
            str(record.get("filename", "unknown")),
            str(record.get("media_type", "image")),
            str(record.get("sha256_hash", "")),
            str(record.get("verdict", "")),
            float(record.get("confidence_pct", 0.0)),
            float(record.get("ensemble_score", 0.0)),
            float(record.get("model_prob", 0.0)),
            float(record.get("fft_score", 0.0)),
            float(record.get("texture_score", 0.0)),
            float(record.get("region_score", 0.0)),
            str(record.get("device_meta", "Not available")),
            str(record.get("location_meta", "Not available")),
            now_str
        )

        if is_pg:

            cur.execute(
                """
                INSERT INTO scan_history (
                    user_id,
                    cert_id,
                    filename,
                    media_type,
                    sha256_hash,
                    verdict,
                    confidence_pct,
                    ensemble_score,
                    model_prob,
                    fft_score,
                    texture_score,
                    region_score,
                    device_meta,
                    location_meta,
                    created_at
                )
                VALUES (
                    %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s
                )
                RETURNING id;
                """,
                params
            )

            inserted = cur.fetchone()

            return (
                int(dict(inserted)["id"])
                if inserted
                else None
            )

        cur.execute(
            """
            INSERT INTO scan_history (
                user_id,
                cert_id,
                filename,
                media_type,
                sha256_hash,
                verdict,
                confidence_pct,
                ensemble_score,
                model_prob,
                fft_score,
                texture_score,
                region_score,
                device_meta,
                location_meta,
                created_at
            )
            VALUES (
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?
            );
            """,
            params
        )

        return cur.lastrowid


# ============================================================
# GET USER SCAN HISTORY
# ============================================================

def get_user_scans(
    user_id: int,
    limit: int = 100
) -> list[dict[str, Any]]:

    """Fetch scan history for a specific user, newest first."""

    with _get_connection() as (conn, is_pg):

        cur = conn.cursor()

        cur.execute(
            _adapt_query(
                """
                SELECT
                    id,
                    cert_id,
                    filename,
                    media_type,
                    sha256_hash,
                    verdict,
                    confidence_pct,
                    ensemble_score,
                    model_prob,
                    fft_score,
                    texture_score,
                    region_score,
                    device_meta,
                    location_meta,
                    created_at
                FROM scan_history
                WHERE user_id = ?
                ORDER BY id DESC
                LIMIT ?;
                """,
                is_pg
            ),
            (user_id, limit)
        )

        return [
            dict(row)
            for row in cur.fetchall()
        ]


# ============================================================
# USER DASHBOARD STATISTICS
# ============================================================

def get_user_stats(user_id: int) -> dict[str, Any]:

    """Return aggregate scan statistics for the dashboard."""

    scans = get_user_scans(
        user_id,
        limit=500
    )

    total = len(scans)

    fake_count = sum(
        1
        for s in scans
        if "FAKE" in str(s.get("verdict", "")).upper()
    )

    real_count = total - fake_count

    avg_conf = (
        sum(
            float(s.get("confidence_pct", 0.0))
            for s in scans
        ) / total
        if total > 0
        else 0.0
    )

    return {
        "total": total,
        "fake": fake_count,
        "real": real_count,
        "avg_conf": avg_conf
    }


# ============================================================
# DELETE INDIVIDUAL SCAN RECORD
# ============================================================

def delete_scan_record(
    scan_id: int,
    user_id: int
) -> bool:

    """Delete a scan record belonging to a specific user."""

    with _get_connection() as (conn, is_pg):

        cur = conn.cursor()

        cur.execute(
            _adapt_query(
                """
                DELETE FROM scan_history
                WHERE id = ? AND user_id = ?;
                """,
                is_pg
            ),
            (
                scan_id,
                user_id
            )
        )

        return cur.rowcount > 0


# ============================================================
# CLEAR ALL USER SCAN HISTORY
# ============================================================

def clear_user_history(user_id: int) -> bool:

    """Delete all scan history belonging to a specific user."""

    with _get_connection() as (conn, is_pg):

        cur = conn.cursor()

        cur.execute(
            _adapt_query(
                """
                DELETE FROM scan_history
                WHERE user_id = ?;
                """,
                is_pg
            ),
            (user_id,)
        )

        return cur.rowcount > 0
