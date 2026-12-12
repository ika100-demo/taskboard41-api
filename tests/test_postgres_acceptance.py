"""Acceptance tests for spec 002 (tasks stored in Postgres)."""

from __future__ import annotations

import socket
import threading
import time
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

UNREACHABLE_URL = "postgresql://taskboard:unused@127.0.0.1:1/taskboard"
OUTAGE_BODY = {"detail": "Task storage unavailable"}


@pytest.fixture()
def empty_db(postgres_url: str, monkeypatch: pytest.MonkeyPatch) -> str:
    """The test database without the tasks table, DATABASE_URL pointing at it."""
    import psycopg

    with psycopg.connect(postgres_url, autocommit=True) as conn:
        conn.execute("DROP TABLE IF EXISTS tasks")
    monkeypatch.setenv("DATABASE_URL", postgres_url)
    return postgres_url


def _new_app() -> Any:
    from taskboard41_api.main import create_app

    return create_app()


def _create(client: TestClient, title: str, due: str | None = None) -> dict:
    r = client.post("/tasks", json={"title": title, "due_date": due})
    assert r.status_code == 201
    return r.json()


def _list(client: TestClient) -> list[dict]:
    r = client.get("/tasks")
    assert r.status_code == 200
    return r.json()


def test_empty_database_creates_storage_itself(empty_db: str) -> None:  # AC-002.1
    with TestClient(_new_app()) as client:
        r = client.get("/tasks")
        assert r.status_code == 200
        assert r.json() == []
        assert client.get("/ready").status_code == 200


def test_tasks_survive_new_process(empty_db: str) -> None:  # AC-002.2
    with TestClient(_new_app()) as first:
        created = [
            _create(first, "A", "2027-01-01"),
            _create(first, "B"),
            _create(first, "C", "2027-03-03"),
        ]
    with TestClient(_new_app()) as second:
        assert _list(second) == created


def test_two_instances_share_tasks(empty_db: str) -> None:  # AC-002.3
    with TestClient(_new_app()) as a, TestClient(_new_app()) as b:
        t1 = _create(a, "one")
        t2 = _create(b, "two", "2027-05-05")
        t3 = _create(a, "three")
        assert _list(a) == [t1, t2, t3]
        assert _list(b) == [t1, t2, t3]


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        ({}, "title"),
        ({"due_date": "2027-01-15"}, "title"),
        ({"title": 42}, "title"),
        ({"title": None}, "title"),
        ({"title": ""}, "title"),
        ({"title": "   "}, "title"),
        ({"title": "\t\n "}, "title"),
        ({"title": "x" * 201}, "title"),
        ({"title": "ok", "due_date": "15.01.2027"}, "due_date"),
        ({"title": "ok", "due_date": "2027-02-30"}, "due_date"),
        ({"title": "ok", "due_date": "2027-01-15T10:00:00"}, "due_date"),
    ],
)
def test_invalid_input_422_nothing_stored(
    empty_db: str, payload: dict, field: str
) -> None:  # AC-002.4
    with TestClient(_new_app()) as client:
        keep = _create(client, "keep")
        r = client.post("/tasks", json=payload)
        assert r.status_code == 422
        detail = r.json()["detail"]
        assert detail
        for item in detail:
            assert {"loc", "type", "msg"} <= set(item)
        assert field in [d["loc"][-1] for d in detail]
        assert _list(client) == [keep]
    with TestClient(_new_app()) as restarted:
        assert _list(restarted) == [keep]


def test_unreachable_database_503(monkeypatch: pytest.MonkeyPatch) -> None:  # AC-002.5
    monkeypatch.setenv("DATABASE_URL", UNREACHABLE_URL)
    with TestClient(_new_app()) as client:
        for call in (
            lambda: client.get("/tasks"),
            lambda: client.post("/tasks", json={"title": "x"}),
            lambda: client.get("/ready"),
        ):
            start = time.monotonic()
            r = call()
            assert time.monotonic() - start < 5
            assert r.status_code == 503
        assert client.get("/tasks").json() == OUTAGE_BODY
        assert client.post("/tasks", json={"title": "x"}).json() == OUTAGE_BODY
        assert client.get("/health").status_code == 200


def _shut(s: socket.socket) -> None:
    """Wake threads blocked on the socket, then release it."""
    for op in (lambda: s.shutdown(socket.SHUT_RDWR), s.close):
        try:
            op()
        except OSError:
            pass


@pytest.fixture()
def hanging_url() -> Iterator[str]:
    """A listener that accepts TCP connections and never answers."""
    server = socket.socket()
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("127.0.0.1", 0))
    server.listen(16)
    server.settimeout(0.2)
    port = server.getsockname()[1]
    held: list[socket.socket] = []
    stop = threading.Event()

    def accept() -> None:
        while not stop.is_set():
            try:
                conn, _ = server.accept()
            except TimeoutError:
                continue
            except OSError:
                return
            held.append(conn)  # hold it open, never read or write

    thread = threading.Thread(target=accept, daemon=True)
    thread.start()
    try:
        yield f"postgresql://taskboard:unused@127.0.0.1:{port}/taskboard"
    finally:
        stop.set()
        thread.join(timeout=2)
        for c in held:
            _shut(c)
        _shut(server)


def test_hanging_database_503_within_5s(  # AC-002.5
    hanging_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATABASE_URL", hanging_url)
    with TestClient(_new_app()) as client:
        for call in (
            lambda: client.get("/tasks"),
            lambda: client.post("/tasks", json={"title": "hang"}),
            lambda: client.get("/ready"),
        ):
            t0 = time.monotonic()
            r = call()
            assert time.monotonic() - t0 < 5
            assert r.status_code == 503
        assert client.get("/health").status_code == 200


class _Proxy:
    """A TCP proxy to Postgres that the test can close and reopen."""

    def __init__(self, target: tuple[str, int]) -> None:
        self.target = target
        self._server: socket.socket | None = None
        self._conns: list[socket.socket] = []
        self._lock = threading.Lock()
        self._closed = True
        # Bind once to reserve the port, then close: connections are refused
        # until start() rebinds the same port with SO_REUSEADDR.
        first = self._bind(0)
        self.port: int = first.getsockname()[1]
        first.close()

    @staticmethod
    def _bind(port: int) -> socket.socket:
        server = socket.socket()
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(("127.0.0.1", port))
        server.listen(16)
        server.settimeout(0.2)  # accept wakes up to see the stop flag
        return server

    def start(self) -> None:
        self._closed = False
        server = self._bind(self.port)
        self._server = server
        threading.Thread(target=self._accept, args=(server,), daemon=True).start()

    def _accept(self, server: socket.socket) -> None:
        while not self._closed and self._server is server:
            try:
                client, _ = server.accept()
            except TimeoutError:
                continue
            except OSError:
                return
            try:
                upstream = socket.create_connection(self.target, timeout=5)
            except OSError:
                _shut(client)
                continue
            upstream.settimeout(None)
            client.settimeout(None)
            with self._lock:
                self._conns += [client, upstream]
            for src, dst in ((client, upstream), (upstream, client)):
                threading.Thread(target=self._pump, args=(src, dst), daemon=True).start()

    @staticmethod
    def _pump(src: socket.socket, dst: socket.socket) -> None:
        try:
            while data := src.recv(65536):
                dst.sendall(data)
        except OSError:
            pass
        finally:
            _shut(src)
            _shut(dst)

    def stop(self) -> None:
        self._closed = True
        server, self._server = self._server, None
        with self._lock:
            conns, self._conns = self._conns, []
        for s in conns:
            _shut(s)  # shutdown wakes pump threads blocked in recv
        if server is not None:
            time.sleep(0.5)  # accept loop sees the flag within its timeout
            _shut(server)


@pytest.fixture()
def proxy(postgres_url: str) -> Iterator[_Proxy]:
    from urllib.parse import urlsplit

    parts = urlsplit(postgres_url)
    p = _Proxy((parts.hostname or "127.0.0.1", parts.port or 5432))
    try:
        yield p
    finally:
        p.stop()


def _proxied_url(postgres_url: str, port: int) -> str:
    from urllib.parse import urlsplit, urlunsplit

    parts = urlsplit(postgres_url)
    userinfo = parts.netloc.rsplit("@", 1)[0]
    return urlunsplit(parts._replace(netloc=f"{userinfo}@127.0.0.1:{port}"))


def test_recovery_after_outage_started_down(  # AC-002.6
    empty_db: str, proxy: _Proxy, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATABASE_URL", _proxied_url(empty_db, proxy.port))
    with TestClient(_new_app()) as client:  # API starts while the database is down
        assert client.get("/tasks").status_code == 503
        assert client.get("/ready").status_code == 503
        proxy.start()
        assert client.get("/ready").status_code == 200
        assert _list(client) == []
        created = _create(client, "after outage")
        assert _list(client) == [created]


def test_recovery_after_outage_while_running(  # AC-002.6
    empty_db: str, proxy: _Proxy, monkeypatch: pytest.MonkeyPatch
) -> None:
    proxy.start()
    monkeypatch.setenv("DATABASE_URL", _proxied_url(empty_db, proxy.port))
    with TestClient(_new_app()) as client:
        before = _create(client, "before")
        proxy.stop()
        assert client.get("/tasks").status_code == 503
        lost = client.post("/tasks", json={"title": "lost"})  # AC-002.5
        assert lost.status_code == 503
        assert client.get("/ready").status_code == 503
        assert client.get("/health").status_code == 200
        proxy.start()
        assert client.get("/ready").status_code == 200
        after = _create(client, "after")
        assert _list(client) == [before, after]
    with TestClient(_new_app()) as other:  # second app on the real database
        assert "lost" not in [t["title"] for t in _list(other)]
