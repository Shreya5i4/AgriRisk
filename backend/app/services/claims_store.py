from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import json
import sqlite3
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.services.errors import AppServiceError


class ClaimsStore:
    def __init__(self, database_path: Path | None = None) -> None:
        configured = database_path or (Path(get_settings().auth_database_path).parent / "claims.sqlite3")
        self.database_path = Path(configured)

    def _connect(self):
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.row_factory = sqlite3.Row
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

    def initialize(self):
        with self._connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS claims (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                user_name TEXT NOT NULL,
                user_email TEXT NOT NULL,
                assessment_inputs TEXT NOT NULL,
                assessment_result TEXT NOT NULL,
                agricultural_context TEXT,
                weather_context TEXT,
                status TEXT NOT NULL DEFAULT 'submitted' CHECK(status IN ('submitted','accepted','rejected')),
                created_at TEXT NOT NULL,
                report TEXT,
                decision_message TEXT,
                decided_by INTEGER,
                decided_at TEXT
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS claims_user_idx ON claims(user_id, created_at DESC)")

    @staticmethod
    def _row(row: sqlite3.Row) -> dict[str, Any]:
        data = dict(row)
        for key in ("assessment_inputs", "assessment_result", "agricultural_context", "weather_context", "report"):
            data[key] = json.loads(data[key]) if data[key] else None
        return data

    def create(self, *, user: dict, inputs: dict, result: dict, agricultural_context: dict | None, weather_context: dict | None):
        self.initialize()
        with self._connection() as db:
            cursor = db.execute(
                """INSERT INTO claims(user_id,user_name,user_email,assessment_inputs,assessment_result,agricultural_context,weather_context,created_at)
                   VALUES(?,?,?,?,?,?,?,?)""",
                (user["id"], user["full_name"], user["email"], json.dumps(inputs), json.dumps(result),
                 json.dumps(agricultural_context) if agricultural_context else None,
                 json.dumps(weather_context) if weather_context else None, datetime.now(timezone.utc).isoformat()),
            )
            return self._row(db.execute("SELECT * FROM claims WHERE id=?", (cursor.lastrowid,)).fetchone())

    def list_for_user(self, user_id: int):
        self.initialize()
        with self._connection() as db:
            return [self._row(row) for row in db.execute("SELECT * FROM claims WHERE user_id=? ORDER BY created_at DESC LIMIT 100", (user_id,))]

    def list_all(self):
        self.initialize()
        with self._connection() as db:
            return [self._row(row) for row in db.execute("SELECT * FROM claims ORDER BY CASE status WHEN 'submitted' THEN 0 ELSE 1 END, created_at DESC LIMIT 250")]

    def get(self, claim_id: int):
        self.initialize()
        with self._connection() as db:
            row = db.execute("SELECT * FROM claims WHERE id=?", (claim_id,)).fetchone()
            if not row:
                raise AppServiceError("Claim not found.", status_code=404, code="claim_not_found")
            return self._row(row)

    def save_weather_context(self, claim_id: int, weather_context: dict[str, Any]):
        self.initialize()
        with self._connection() as db:
            row = db.execute("SELECT id FROM claims WHERE id=?", (claim_id,)).fetchone()
            if not row:
                raise AppServiceError("Claim not found.", status_code=404, code="claim_not_found")
            db.execute(
                "UPDATE claims SET weather_context=? WHERE id=?",
                (json.dumps(weather_context), claim_id),
            )
            return self._row(db.execute("SELECT * FROM claims WHERE id=?", (claim_id,)).fetchone())

    def save_report(self, claim_id: int, report: dict):
        self.initialize()
        with self._connection() as db:
            row = db.execute("SELECT report FROM claims WHERE id=?", (claim_id,)).fetchone()
            if not row:
                raise AppServiceError("Claim not found.", status_code=404, code="claim_not_found")
            if row["report"]:
                return self._row(db.execute("SELECT * FROM claims WHERE id=?", (claim_id,)).fetchone())
            db.execute("UPDATE claims SET report=? WHERE id=?", (json.dumps(report), claim_id))
            return self._row(db.execute("SELECT * FROM claims WHERE id=?", (claim_id,)).fetchone())

    def decide(self, claim_id: int, status: str, message: str, admin_id: int):
        self.initialize()
        with self._connection() as db:
            row = db.execute("SELECT * FROM claims WHERE id=?", (claim_id,)).fetchone()
            if not row:
                raise AppServiceError("Claim not found.", status_code=404, code="claim_not_found")
            if not row["report"]:
                raise AppServiceError("Generate the evidence report before deciding this claim.", status_code=409, code="report_required")
            if row["status"] != "submitted":
                raise AppServiceError("This claim already has a final decision.", status_code=409, code="claim_already_decided")
            db.execute("UPDATE claims SET status=?,decision_message=?,decided_by=?,decided_at=? WHERE id=?",
                       (status, message.strip(), admin_id, datetime.now(timezone.utc).isoformat(), claim_id))
            return self._row(db.execute("SELECT * FROM claims WHERE id=?", (claim_id,)).fetchone())


def get_claims_store() -> ClaimsStore:
    return ClaimsStore()
