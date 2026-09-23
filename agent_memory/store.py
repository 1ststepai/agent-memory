"""SQLite is the source of truth. JSONL is an append-only local audit log.

Remote sync is off unless ``remoteSync`` is boolean true in config.json.
This module never opens a network connection.
"""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from dataclasses import dataclass
from pathlib import Path

from agent_memory.dedup import classify_duplicate, merged_body, similarity
from agent_memory.paths import (
    clean_agent,
    clean_body,
    clean_project,
    clean_type,
    utc_now,
)

DEFAULT_CONFIG = {"remoteSync": False, "remoteUrl": None}

SCHEMA = """
CREATE TABLE IF NOT EXISTS memories (
  id TEXT PRIMARY KEY,
  type TEXT NOT NULL,
  project TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  source_agent TEXT NOT NULL,
  body TEXT NOT NULL,
  status TEXT NOT NULL,
  duplicate_of TEXT
);
CREATE INDEX IF NOT EXISTS idx_memories_lookup
  ON memories(project, type, status, updated_at);
"""


@dataclass
class Memory:
    id: str
    type: str
    project: str
    created_at: str
    updated_at: str
    source_agent: str
    body: str
    status: str
    duplicate_of: str | None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "type": self.type,
            "project": self.project,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "source_agent": self.source_agent,
            "body": self.body,
            "status": self.status,
            "duplicate_of": self.duplicate_of,
        }


@dataclass
class WriteResult:
    action: str
    memory: Memory
    matched_id: str | None = None

    def to_dict(self) -> dict:
        return {
            "action": self.action,
            "matched_id": self.matched_id,
            "memory": self.memory.to_dict(),
        }


def _restrict(path: Path) -> None:
    if os.name == "nt":
        return
    os.chmod(path, 0o700 if path.is_dir() else 0o600)


def _row(row: sqlite3.Row) -> Memory:
    return Memory(
        id=row["id"],
        type=row["type"],
        project=row["project"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        source_agent=row["source_agent"],
        body=row["body"],
        status=row["status"],
        duplicate_of=row["duplicate_of"],
    )


def _like(term: str) -> str:
    escaped = term.lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


class Store:
    def __init__(self, home: Path):
        self.home = home
        self.db_path = home / "memory.sqlite"
        self.log_path = home / "memory.jsonl"
        self.config_path = home / "config.json"

    def ensure(self) -> None:
        self.home.mkdir(parents=True, exist_ok=True)
        _restrict(self.home)
        if not self.config_path.exists():
            self.config_path.write_text(json.dumps(DEFAULT_CONFIG, indent=2) + "\n", encoding="utf-8")
            _restrict(self.config_path)
        conn = sqlite3.connect(self.db_path, timeout=5)
        try:
            conn.executescript(SCHEMA)
            conn.commit()
        finally:
            conn.close()
        _restrict(self.db_path)
        if not self.log_path.exists():
            self.log_path.write_text("", encoding="utf-8")
            _restrict(self.log_path)

    def connect(self) -> sqlite3.Connection:
        self.ensure()
        conn = sqlite3.connect(self.db_path, timeout=5)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        return conn

    def read_config(self) -> dict:
        self.ensure()
        try:
            data = json.loads(self.config_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        remote_url = data.get("remoteUrl")
        if remote_url is not None and not isinstance(remote_url, str):
            remote_url = None
        return {"remoteSync": data.get("remoteSync") is True, "remoteUrl": remote_url}

    def write_config(self, config: dict) -> None:
        """Persist config. Callers must not flip remoteSync on casually."""
        self.ensure()
        payload = {
            "remoteSync": config.get("remoteSync") is True,
            "remoteUrl": config.get("remoteUrl") if isinstance(config.get("remoteUrl"), str) else None,
        }
        self.config_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        _restrict(self.config_path)

    def sync(self) -> tuple[int, str]:
        """Report sync state. Never sends data."""
        if self.read_config()["remoteSync"] is not True:
            return 0, (
                "Remote sync is off. Memories stay on this machine "
                f"({self.home}). Nothing was sent. "
                "Opt in only by setting remoteSync to true in config.json; "
                "the sync client is not implemented yet."
            )
        return 2, (
            "remoteSync is true in config.json, but no sync client is implemented. "
            "Nothing was sent."
        )

    def remember(
        self,
        *,
        body: str,
        type: str,
        project: str,
        source_agent: str | None = None,
        force: bool = False,
    ) -> WriteResult:
        text = clean_body(body)
        kind = clean_type(type)
        project_tag = clean_project(project)
        agent = clean_agent(source_agent)
        now = utc_now()
        conn = self.connect()
        try:
            match: Memory | None = None
            action: str | None = None
            if not force:
                best_score = -1.0
                for cand in self._candidates(conn, project_tag, kind):
                    verdict = classify_duplicate(text, cand.body)
                    if verdict is None:
                        continue
                    score = similarity(text, cand.body)
                    if score > best_score:
                        best_score = score
                        match = cand
                        action = verdict
            if action == "merge" and match is not None:
                kept = merged_body(match.body, text)
                conn.execute(
                    "UPDATE memories SET updated_at = ?, body = ? WHERE id = ?",
                    (now, kept, match.id),
                )
                conn.commit()
                memory = self._get(conn, match.id)
                if memory is None:
                    raise RuntimeError(f"merged memory {match.id} disappeared")
                result = WriteResult("merged", memory, match.id)
            else:
                status = "flagged" if action == "flag" and match is not None else "active"
                duplicate_of = match.id if status == "flagged" and match is not None else None
                memory_id = "am_" + uuid.uuid4().hex[:12]
                conn.execute(
                    """
                    INSERT INTO memories (
                      id, type, project, created_at, updated_at,
                      source_agent, body, status, duplicate_of
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (memory_id, kind, project_tag, now, now, agent, text, status, duplicate_of),
                )
                conn.commit()
                memory = self._get(conn, memory_id)
                if memory is None:
                    raise RuntimeError(f"inserted memory {memory_id} disappeared")
                result = WriteResult("flagged" if status == "flagged" else "created", memory, duplicate_of)
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        self._append(
            {
                "op": result.action,
                "id": result.memory.id,
                "at": result.memory.updated_at,
                "type": result.memory.type,
                "project": result.memory.project,
                "source_agent": agent,
                "body": text,
                "status": result.memory.status,
                "duplicate_of": result.memory.duplicate_of,
                "matched_id": result.matched_id,
            }
        )
        return result

    def query(
        self,
        *,
        project: str | None = None,
        type: str | None = None,
        keyword: str | None = None,
        since: str | None = None,
        limit: int = 20,
        include_flagged: bool = False,
        include_global: bool = False,
    ) -> list[Memory]:
        clauses = ["status = 'active'"] if not include_flagged else ["status IN ('active', 'flagged')"]
        params: list[object] = []
        project_tag = clean_project(project) if project else None
        scoped_global = bool(project_tag and include_global and project_tag != "global")
        if scoped_global:
            clauses.append("project IN (?, 'global')")
            params.append(project_tag)
        elif project_tag:
            clauses.append("project = ?")
            params.append(project_tag)
        if type:
            clauses.append("type = ?")
            params.append(clean_type(type))
        if since:
            clauses.append("updated_at >= ?")
            params.append(since)
        if keyword:
            for term in keyword.split():
                if not term.strip():
                    continue
                clauses.append("lower(body) LIKE ? ESCAPE '\\'")
                params.append(_like(term.strip()))
        order = "updated_at DESC"
        if scoped_global:
            order = "CASE WHEN project = ? THEN 0 ELSE 1 END, updated_at DESC"
            params.append(project_tag)
        bounded = max(1, min(int(limit), 200))
        params.append(bounded)
        sql = f"SELECT * FROM memories WHERE {' AND '.join(clauses)} ORDER BY {order} LIMIT ?"
        conn = self.connect()
        try:
            rows = conn.execute(sql, params).fetchall()
        finally:
            conn.close()
        return [_row(row) for row in rows]

    def get(self, memory_id: str) -> Memory | None:
        conn = self.connect()
        try:
            return self._get(conn, memory_id)
        finally:
            conn.close()

    def forget(self, memory_id: str) -> Memory | None:
        conn = self.connect()
        try:
            current = self._get(conn, memory_id)
            if current is None or current.status == "forgotten":
                return None
            now = utc_now()
            conn.execute(
                "UPDATE memories SET status = 'forgotten', updated_at = ? WHERE id = ?",
                (now, memory_id),
            )
            conn.commit()
            updated = self._get(conn, memory_id)
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        if updated is None:
            return None
        self._append(
            {
                "op": "forget",
                "id": updated.id,
                "at": updated.updated_at,
                "type": updated.type,
                "project": updated.project,
                "source_agent": updated.source_agent,
                "body": updated.body,
                "status": updated.status,
                "duplicate_of": updated.duplicate_of,
                "matched_id": None,
            }
        )
        return updated

    def format_session(self, entries: list[Memory], project: str, truncate: int | None = None) -> str:
        sync = "on (client not implemented)" if self.read_config()["remoteSync"] else "off"
        lines = [
            "agent-memory session context",
            f"project: {project}",
            f"store: {self.home}",
            f"remote sync: {sync}",
        ]
        if not entries:
            lines.append("(no active memories)")
            return "\n".join(lines)
        lines.append(f"{len(entries)} active memories:")
        for item in entries:
            body = item.body
            if truncate is not None and len(body) > truncate:
                body = body[:truncate] + "…"
            lines.append(
                f"- [{item.type}] ({item.project}, {item.source_agent}, {item.updated_at}) {body}"
            )
        return "\n".join(lines)

    def _candidates(self, conn: sqlite3.Connection, project: str, type_: str) -> list[Memory]:
        rows = conn.execute(
            """
            SELECT * FROM memories
            WHERE project = ? AND type = ? AND status IN ('active', 'flagged')
            ORDER BY updated_at DESC
            LIMIT 300
            """,
            (project, type_),
        ).fetchall()
        return [_row(row) for row in rows]

    def _get(self, conn: sqlite3.Connection, memory_id: str) -> Memory | None:
        row = conn.execute("SELECT * FROM memories WHERE id = ?", (memory_id,)).fetchone()
        return _row(row) if row is not None else None

    def _append(self, record: dict) -> None:
        with self.log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
        _restrict(self.log_path)
