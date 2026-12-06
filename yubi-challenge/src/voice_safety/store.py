from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from threading import RLock
from .schemas import AuditResult


class IdempotencyConflict(ValueError):
    pass


class AuditStore:
    def __init__(self, path: str | Path):
        self.path = str(path)
        self.lock = RLock()
        with self._db() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("CREATE TABLE IF NOT EXISTS audits (call_id TEXT PRIMARY KEY, payload_hash TEXT NOT NULL, result TEXT NOT NULL, review TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS review_events (id INTEGER PRIMARY KEY AUTOINCREMENT, call_id TEXT NOT NULL, reviewer TEXT NOT NULL, decision TEXT NOT NULL, note TEXT NOT NULL, reviewed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        return db

    @contextmanager
    def _db(self):
        db = self._connect()
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def get(self, call_id: str) -> AuditResult | None:
        with self._db() as db:
            row = db.execute("SELECT result FROM audits WHERE call_id=?", (call_id,)).fetchone()
        return AuditResult.model_validate_json(row["result"]) if row else None

    def save(self, result: AuditResult, payload_hash: str) -> AuditResult:
        with self.lock, self._db() as db:
            row = db.execute("SELECT payload_hash,result FROM audits WHERE call_id=?", (result.call_id,)).fetchone()
            if row:
                if row["payload_hash"] != payload_hash:
                    raise IdempotencyConflict("call_id already exists with different content")
                prior = AuditResult.model_validate_json(row["result"])
                prior.duplicate = True
                return prior
            db.execute("INSERT INTO audits(call_id,payload_hash,result) VALUES(?,?,?)",
                       (result.call_id, payload_hash, result.model_dump_json()))
        return result

    def list(self, limit: int = 100) -> list[AuditResult]:
        with self._db() as db:
            rows = db.execute("SELECT result FROM audits ORDER BY rowid DESC LIMIT ?", (limit,)).fetchall()
        return [AuditResult.model_validate_json(row["result"]) for row in rows]

    def review(self, call_id: str, payload: dict) -> bool:
        with self._db() as db:
            cur = db.execute("UPDATE audits SET review=? WHERE call_id=?", (json.dumps(payload), call_id))
            if cur.rowcount:
                db.execute("INSERT INTO review_events(call_id,reviewer,decision,note) VALUES(?,?,?,?)",
                           (call_id, payload["reviewer"], payload["decision"], payload["note"]))
            return cur.rowcount > 0

    def review_history(self, call_id: str) -> list[dict]:
        with self._db() as db:
            rows = db.execute("SELECT reviewer,decision,note,reviewed_at FROM review_events WHERE call_id=? ORDER BY id", (call_id,)).fetchall()
        return [dict(row) for row in rows]

    def review_queue(self, limit: int = 100) -> list[AuditResult]:
        with self._db() as db:
            rows = db.execute("SELECT result FROM audits WHERE review IS NULL ORDER BY rowid LIMIT ?", (limit,)).fetchall()
        return [result for row in rows if (result := AuditResult.model_validate_json(row["result"])).review_required]

    def analytics(self) -> dict:
        rows = self.list(100000)
        return {"total": len(rows), "safe": sum(r.status == "safe" for r in rows),
                "flagged": sum(r.status == "flagged" for r in rows),
                "review_required": sum(r.review_required for r in rows),
                "mean_risk": round(sum(r.risk_score for r in rows) / len(rows), 2) if rows else 0}
