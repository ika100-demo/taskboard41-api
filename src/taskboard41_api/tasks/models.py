"""Task request and response models."""

import re
from datetime import date
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, StrictStr, field_validator

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="ignore")

    title: StrictStr = Field(max_length=200)
    due_date: date | None = None

    @field_validator("title")
    @classmethod
    def _title_not_blank(cls, value: str) -> str:
        if value.strip() == "":
            raise ValueError("title must not be blank")
        if "\x00" in value:
            raise ValueError("title must not contain NUL characters")
        return value

    @field_validator("due_date", mode="before")
    @classmethod
    def _due_date_iso(cls, value: Any) -> date | None:
        if value is None:
            return None
        if isinstance(value, str) and _DATE_RE.fullmatch(value):
            try:
                return date.fromisoformat(value)
            except ValueError as exc:
                raise ValueError("due_date must be a valid date") from exc
        raise ValueError("due_date must be a date in YYYY-MM-DD format")


class Task(BaseModel):
    id: str
    title: str
    due_date: date | None
