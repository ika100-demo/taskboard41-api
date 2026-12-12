"""Shared pytest fixtures."""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from taskboard41_api.main import app
from taskboard41_api.tasks import TaskStore, get_task_store


@pytest.fixture(scope="session")
def postgres_url() -> Iterator[str]:
    """A postgresql:// URL of the test Postgres (TEST_DATABASE_URL or testcontainers)."""
    url = os.environ.get("TEST_DATABASE_URL")
    if url:
        yield url
        return
    from testcontainers.postgres import PostgresContainer

    with PostgresContainer("postgres:16-alpine", driver=None) as pg:
        yield pg.get_connection_url()


@pytest.fixture(autouse=True)
def task_store() -> Iterator[TaskStore]:
    """A fresh TaskStore per test, injected in place of the module store."""
    store = TaskStore()
    app.dependency_overrides[get_task_store] = lambda: store
    yield store
    app.dependency_overrides.pop(get_task_store, None)


@pytest.fixture()
def client() -> TestClient:
    """A TestClient for the FastAPI application."""
    return TestClient(app)
