from __future__ import annotations

from datetime import datetime, timedelta, timezone
from contextlib import contextmanager
import hashlib
import hmac
import re
import secrets
import sqlite3
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.services.errors import AppServiceError


EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
SESSION_COOKIE = "agririsk_session"
SCRYPT_N = 2**14


class AuthStore:
    """Local account and session store; claim records live in the claims store."""

    def __init__(self, database_path: Path | None = None) -> None:
        self.database_path = Path(database_path or get_settings().auth_database_path)

    def _connect(self) -> sqlite3.Connection:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    @contextmanager
    def _connection(self):
        connection = self._connect()
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        with self._connection() as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS auth_users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    full_name TEXT NOT NULL,
                    email TEXT NOT NULL UNIQUE,
                    password_salt BLOB NOT NULL,
                    password_hash BLOB NOT NULL,
                    created_at TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'user' CHECK(role IN ('user','admin'))
                )"""
            )
            columns = {row["name"] for row in connection.execute("PRAGMA table_info(auth_users)")}
            if "role" not in columns:
                connection.execute("ALTER TABLE auth_users ADD COLUMN role TEXT NOT NULL DEFAULT 'user'")
            connection.execute(
                """CREATE TABLE IF NOT EXISTS auth_sessions (
                    token_hash TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES auth_users(id) ON DELETE CASCADE,
                    expires_at TEXT NOT NULL
                )"""
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS auth_sessions_user_idx ON auth_sessions(user_id)"
            )

    @staticmethod
    def normalize_email(email: str) -> str:
        normalized = email.strip().casefold()
        if not EMAIL_PATTERN.fullmatch(normalized):
            raise AppServiceError("Enter a valid email address.", status_code=422, code="invalid_email")
        return normalized

    @staticmethod
    def _hash_password(password: str, salt: bytes) -> bytes:
        return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=SCRYPT_N, r=8, p=1, dklen=64)

    @staticmethod
    def _public_user(row: sqlite3.Row) -> dict[str, Any]:
        return {"id": int(row["id"]), "full_name": row["full_name"], "email": row["email"], "role": row["role"]}

    def register(self, full_name: str, email: str, password: str) -> tuple[dict[str, Any], str]:
        self.initialize()
        normalized_email = self.normalize_email(email)
        normalized_name = " ".join(full_name.split())
        if len(normalized_name) < 2:
            raise AppServiceError("Enter your name.", status_code=422, code="invalid_name")
        salt = secrets.token_bytes(16)
        password_hash = self._hash_password(password, salt)
        now = datetime.now(timezone.utc)
        session_token = secrets.token_urlsafe(32)
        expires_at = now + timedelta(days=get_settings().auth_session_days)
        try:
            with self._connection() as connection:
                cursor = connection.execute(
                    "INSERT INTO auth_users(full_name,email,password_salt,password_hash,created_at) VALUES(?,?,?,?,?)",
                    (normalized_name, normalized_email, salt, password_hash, now.isoformat()),
                )
                user_id = int(cursor.lastrowid)
                connection.execute(
                    "INSERT INTO auth_sessions(token_hash,user_id,expires_at) VALUES(?,?,?)",
                    (self._token_hash(session_token), user_id, expires_at.isoformat()),
                )
                user = connection.execute("SELECT * FROM auth_users WHERE id=?", (user_id,)).fetchone()
        except sqlite3.IntegrityError as exc:
            raise AppServiceError("An account with that email already exists.", status_code=409, code="email_in_use") from exc
        return self._public_user(user), session_token

    def login(self, email: str, password: str) -> tuple[dict[str, Any], str]:
        self.initialize()
        normalized_email = self.normalize_email(email)
        with self._connection() as connection:
            user = connection.execute("SELECT * FROM auth_users WHERE email=?", (normalized_email,)).fetchone()
            if user is None:
                raise AppServiceError("Email or password is incorrect.", status_code=401, code="invalid_credentials")
            candidate = self._hash_password(password, bytes(user["password_salt"]))
            if not hmac.compare_digest(candidate, bytes(user["password_hash"])):
                raise AppServiceError("Email or password is incorrect.", status_code=401, code="invalid_credentials")
            now = datetime.now(timezone.utc)
            connection.execute("DELETE FROM auth_sessions WHERE expires_at < ?", (now.isoformat(),))
            token = secrets.token_urlsafe(32)
            expires_at = now + timedelta(days=get_settings().auth_session_days)
            connection.execute(
                "INSERT INTO auth_sessions(token_hash,user_id,expires_at) VALUES(?,?,?)",
                (self._token_hash(token), int(user["id"]), expires_at.isoformat()),
            )
            return self._public_user(user), token

    @staticmethod
    def _token_hash(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def get_user_for_token(self, token: str | None) -> dict[str, Any] | None:
        if not token:
            return None
        self.initialize()
        now = datetime.now(timezone.utc).isoformat()
        with self._connection() as connection:
            row = connection.execute(
                """SELECT u.* FROM auth_sessions s
                   JOIN auth_users u ON u.id=s.user_id
                   WHERE s.token_hash=? AND s.expires_at > ?""",
                (self._token_hash(token), now),
            ).fetchone()
            return self._public_user(row) if row else None

    def delete_session(self, token: str | None) -> None:
        if not token:
            return
        self.initialize()
        with self._connection() as connection:
            connection.execute("DELETE FROM auth_sessions WHERE token_hash=?", (self._token_hash(token),))


def get_auth_store() -> AuthStore:
    return AuthStore()
