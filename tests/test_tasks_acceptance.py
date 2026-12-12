"""Acceptance tests for spec 001 (create and list tasks in memory)."""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient


def _ids(client: TestClient) -> list[str]:
    response = client.get("/tasks")
    assert response.status_code == 200
    return [t["id"] for t in response.json()]


def _loc_fields(response) -> list[str]:  # type: ignore[no-untyped-def]
    return [d["loc"][-1] for d in response.json()["detail"]]


def test_create_task_with_due_date() -> None:  # AC-001.1
    client = TestClient(_app())
    r = client.post("/tasks", json={"title": "Buy milk", "due_date": "2027-01-15"})
    assert r.status_code == 201
    body = r.json()
    assert isinstance(body["id"], str) and body["id"]
    assert body["title"] == "Buy milk"
    assert body["due_date"] == "2027-01-15"


@pytest.mark.parametrize(
    "payload",
    [{"title": "Call Anna"}, {"title": "Call Anna", "due_date": None}],
)
def test_create_task_without_due_date(payload: dict) -> None:  # AC-001.2
    client = TestClient(_app())
    r = client.post("/tasks", json=payload)
    assert r.status_code == 201
    body = r.json()
    assert "due_date" in body
    assert body["due_date"] is None


def test_list_tasks_in_creation_order() -> None:  # AC-001.3
    client = TestClient(_app())
    before = len(client.get("/tasks").json())
    created = []
    for title, due in [("A", "2027-01-01"), ("B", None), ("C", "2027-03-03")]:
        r = client.post("/tasks", json={"title": title, "due_date": due})
        assert r.status_code == 201
        created.append(r.json())
    listed = client.get("/tasks")
    assert listed.status_code == 200
    assert listed.json()[before:] == created


def test_list_tasks_empty_at_start() -> None:  # AC-001.3
    # Relies on the autouse `task_store` fixture that gives each test a fresh store.
    client = TestClient(_app())
    r = client.get("/tasks")
    assert r.status_code == 200
    assert r.json() == []


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"due_date": "2027-01-15"},
        {"title": 42},
        {"title": None},
        {"title": ["x"]},
        {"title": ""},
        {"title": "   "},
        {"title": "\t\n "},
    ],
)
def test_invalid_title_rejected(payload: dict) -> None:  # AC-001.4
    client = TestClient(_app())
    before = _ids(client)
    r = client.post("/tasks", json=payload)
    assert r.status_code == 422
    assert "title" in _loc_fields(r)
    assert _ids(client) == before


def test_title_length_limit() -> None:  # AC-001.5
    client = TestClient(_app())
    before = _ids(client)
    r = client.post("/tasks", json={"title": "x" * 201})
    assert r.status_code == 422
    assert "title" in _loc_fields(r)
    assert _ids(client) == before
    ok = client.post("/tasks", json={"title": "y" * 200})
    assert ok.status_code == 201
    assert ok.json()["title"] == "y" * 200


@pytest.mark.parametrize(
    "due", ["15.01.2027", "2027-02-30", "2027-01-15T10:00:00", "", "tomorrow", 20270115]
)
def test_invalid_due_date_rejected(due: object) -> None:  # AC-001.6
    client = TestClient(_app())
    before = _ids(client)
    r = client.post("/tasks", json={"title": "Bad date", "due_date": due})
    assert r.status_code == 422
    assert "due_date" in _loc_fields(r)
    assert _ids(client) == before


def test_ids_are_distinct() -> None:  # AC-001.7
    client = TestClient(_app())
    responses = [client.post("/tasks", json={"title": "same"}) for _ in range(5)]
    assert [r.status_code for r in responses] == [201] * 5
    ids = [r.json()["id"] for r in responses]
    assert len(set(ids)) == 5


def _app():  # type: ignore[no-untyped-def]
    from taskboard41_api.main import app

    return app


def _unique() -> str:
    return f"smoke-{uuid.uuid4()}"
