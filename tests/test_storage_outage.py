"""Unit tests: an unreachable database yields the documented 503 answers."""

from __future__ import annotations

import time
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from taskboard41_api.main import create_app

REFUSED_URL = "postgresql://taskboard:unused@127.0.0.1:1/taskboard"  # pragma: allowlist secret


@pytest.fixture()
def outage_client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("DATABASE_URL", REFUSED_URL)
    with TestClient(create_app()) as c:
        yield c


def _timed(call):  # type: ignore[no-untyped-def]
    start = time.monotonic()
    response = call()
    assert time.monotonic() - start < 5
    return response


def test_list_tasks_answers_503(outage_client: TestClient) -> None:
    r = _timed(lambda: outage_client.get("/tasks"))
    assert r.status_code == 503
    assert r.json() == {"detail": "Task storage unavailable"}


def test_create_task_answers_503(outage_client: TestClient) -> None:
    r = _timed(lambda: outage_client.post("/tasks", json={"title": "x"}))
    assert r.status_code == 503
    assert r.json() == {"detail": "Task storage unavailable"}


def test_ready_answers_503(outage_client: TestClient) -> None:
    r = _timed(lambda: outage_client.get("/ready"))
    assert r.status_code == 503
    assert r.json() == {"status": "unavailable"}


def test_health_stays_200(outage_client: TestClient) -> None:
    r = _timed(lambda: outage_client.get("/health"))
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}
