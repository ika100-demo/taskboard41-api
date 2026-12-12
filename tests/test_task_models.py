"""Unit tests for the task models."""

from datetime import date
from typing import Any

import pytest
from pydantic import ValidationError

from taskboard41_api.tasks.models import Task, TaskCreate


def test_title_200_chars_accepted() -> None:
    assert len(TaskCreate(title="a" * 200).title) == 200


def test_title_201_chars_rejected() -> None:
    with pytest.raises(ValidationError):
        TaskCreate(title="a" * 201)


@pytest.mark.parametrize("title", ["", " ", " \t\n "])
def test_blank_title_rejected(title: str) -> None:
    with pytest.raises(ValidationError):
        TaskCreate(title=title)


def test_nul_in_title_rejected() -> None:
    with pytest.raises(ValidationError) as exc_info:
        TaskCreate(title="a\x00b")
    errors = exc_info.value.errors()
    assert errors[0]["type"] == "value_error"
    assert errors[0]["loc"] == ("title",)


def test_title_kept_untrimmed() -> None:
    assert TaskCreate(title="  x ").title == "  x "


@pytest.mark.parametrize("title", [1, None, ["a"], True])
def test_non_string_title_rejected(title: Any) -> None:
    with pytest.raises(ValidationError):
        TaskCreate(title=title)


def test_missing_title_rejected() -> None:
    with pytest.raises(ValidationError):
        TaskCreate()  # type: ignore[call-arg]


@pytest.mark.parametrize(
    "value", ["15.01.2027", "2027-02-30", "2027-01-15T10:00:00", "", 20270115, 1.5, True]
)
def test_bad_due_date_rejected(value: Any) -> None:
    with pytest.raises(ValidationError):
        TaskCreate(title="t", due_date=value)


def test_valid_due_date() -> None:
    assert TaskCreate(title="t", due_date="2027-01-15").due_date == date(2027, 1, 15)


def test_null_and_absent_due_date() -> None:
    assert TaskCreate(title="t", due_date=None).due_date is None
    assert TaskCreate(title="t").due_date is None


def test_unknown_field_ignored() -> None:
    m = TaskCreate.model_validate({"title": "t", "extra": 1})
    assert not hasattr(m, "extra")


def test_task_serializes_due_date() -> None:
    assert Task(id="1", title="t", due_date=date(2027, 1, 15)).model_dump(mode="json") == {
        "id": "1",
        "title": "t",
        "due_date": "2027-01-15",
    }
    assert Task(id="1", title="t", due_date=None).model_dump(mode="json")["due_date"] is None
