"""Postgres connection helper: one fresh, time-limited connection per use."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import psycopg
import structlog

CONNECT_TIMEOUT_S = 4
QUERY_TIMEOUT_MS = 4000

log = structlog.get_logger()


class StorageUnavailable(Exception):  # noqa: N818
    """The task storage cannot be reached or failed."""


class Database:
    """Opens a new connection per use; no pool, no cached connection."""

    def __init__(self, url: str | None) -> None:
        self._url = url

    @contextmanager
    def connection(self) -> Iterator[psycopg.Connection[Any]]:
        if not self._url:
            log.warning("storage_unavailable", error="MissingDatabaseUrl")
            raise StorageUnavailable("DATABASE_URL is not set")
        try:
            conn = psycopg.connect(
                self._url,
                connect_timeout=CONNECT_TIMEOUT_S,
                options=(
                    f"-c statement_timeout={QUERY_TIMEOUT_MS} -c lock_timeout={QUERY_TIMEOUT_MS}"
                ),
                tcp_user_timeout=QUERY_TIMEOUT_MS,
                keepalives=1,
                keepalives_idle=5,
                keepalives_interval=2,
                keepalives_count=2,
            )
            # psycopg 3: leaving `with conn:` commits or rolls back, then closes.
            with conn:
                yield conn
        except psycopg.Error as exc:
            log.warning("storage_unavailable", error=type(exc).__name__)
            raise StorageUnavailable("Task storage unavailable") from exc

    def ping(self) -> None:
        with self.connection() as conn:
            conn.execute("SELECT 1")
