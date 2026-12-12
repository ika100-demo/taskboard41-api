"""Unit tests for the in-memory task store."""

from datetime import date

from taskboard41_api.tasks.store import TaskStore


def test_empty_store_lists_nothing() -> None:
    assert TaskStore().list() == []


def test_order_is_preserved() -> None:
    store = TaskStore()
    for title in ("A", "B", "C"):
        store.add(title, None)
    assert [t.title for t in store.list()] == ["A", "B", "C"]


def test_add_returns_task_with_fields() -> None:
    task = TaskStore().add("A", date(2030, 1, 2))
    assert task.title == "A"
    assert task.due_date == date(2030, 1, 2)


def test_ids_are_distinct() -> None:
    store = TaskStore()
    ids = {store.add("x", None).id for _ in range(500)}
    assert len(ids) == 500


def test_returned_list_is_a_copy() -> None:
    store = TaskStore()
    store.add("A", None)
    snapshot = store.list()
    snapshot.clear()
    assert len(store.list()) == 1
