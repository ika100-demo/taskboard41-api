"""Tests for the Postgres task store."""

from datetime import date

from taskboard41_api.db import Database
from taskboard41_api.tasks.store import TaskStore


def _store(url: str) -> TaskStore:
    return TaskStore(Database(url))


def test_empty_store_lists_nothing(postgres_url: str) -> None:
    assert _store(postgres_url).list() == []


def test_order_is_preserved_across_instances(postgres_url: str) -> None:
    writer = _store(postgres_url)
    for title in ("A", "B", "C"):
        writer.add(title, None)
    assert [t.title for t in _store(postgres_url).list()] == ["A", "B", "C"]


def test_add_returns_task_with_fields(postgres_url: str) -> None:
    store = _store(postgres_url)
    task = store.add("A", date(2030, 1, 2))
    assert task.title == "A"
    assert task.due_date == date(2030, 1, 2)
    assert store.list() == [task]


def test_ids_are_distinct(postgres_url: str) -> None:
    store = _store(postgres_url)
    ids = {store.add("x", None).id for _ in range(50)}
    assert len(ids) == 50
