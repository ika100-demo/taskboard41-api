"""Postgres-backed task store."""

from __future__ import annotations

import threading
import uuid
from datetime import date

from taskboard41_api.db import Database
from taskboard41_api.tasks.models import Task

_SCHEMA_LOCK_KEY = 4141002

_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS tasks (
    seq        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id         UUID        NOT NULL UNIQUE,
    title      TEXT        NOT NULL CHECK (char_length(title) BETWEEN 1 AND 200),
    due_date   DATE        NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""


class TaskStore:
    def __init__(self, db: Database) -> None:
        self._db = db
        self._lock = threading.Lock()
        self._schema_ready = False

    def ensure_schema(self) -> None:
        with self._db.connection() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(%s)", (_SCHEMA_LOCK_KEY,))
            conn.execute(_CREATE_TABLE)
        self._schema_ready = True

    def _ensure(self) -> None:
        if self._schema_ready:
            return
        with self._lock:
            if not self._schema_ready:
                self.ensure_schema()

    def add(self, title: str, due_date: date | None) -> Task:
        self._ensure()
        task_id = uuid.uuid4()
        with self._db.connection() as conn:
            row = conn.execute(
                "INSERT INTO tasks (id, title, due_date) VALUES (%s, %s, %s) "
                "RETURNING id, title, due_date",
                (task_id, title, due_date),
            ).fetchone()
        if row is None:  # INSERT ... RETURNING always yields a row
            raise RuntimeError("insert returned no row")
        return Task(id=str(row[0]), title=row[1], due_date=row[2])

    def list(self) -> list[Task]:
        self._ensure()
        with self._db.connection() as conn:
            rows = conn.execute("SELECT id, title, due_date FROM tasks ORDER BY seq").fetchall()
        return [Task(id=str(r[0]), title=r[1], due_date=r[2]) for r in rows]

    def ping(self) -> None:
        self._db.ping()
