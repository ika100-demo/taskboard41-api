"""Shared pytest fixtures."""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from taskboard41_api.db import Database
from taskboard41_api.main import app
from taskboard41_api.tasks import TaskStore


@pytest.fixture(scope="session")
def postgres_url() -> Iterator[str]:
    """A postgresql:// URL of the test Postgres (TEST_DATABASE_URL or testcontainers)."""
    url = os.environ.get("TEST_DATABASE_URL")
    if url:
        yield url
        return
    from testcontainers.postgres import PostgresContainer

    with PostgresContainer("postgres:16-alpine") as pg:
        yield pg.get_connection_url(driver=None)


@pytest.fixture(autouse=True)
def task_store(request: pytest.FixtureRequest) -> Iterator[TaskStore | None]:
    """Fresh empty database per test; the module app uses it. Smoke tests skip it."""
    if request.node.get_closest_marker("smoke") is not None:
        yield None
        return
    import psycopg

    url: str = request.getfixturevalue("postgres_url")
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute("DROP TABLE IF EXISTS tasks")
    previous = app.state.task_store
    store = TaskStore(Database(url))
    app.state.task_store = store
    yield store
    app.state.task_store = previous


@pytest.fixture()
def client() -> TestClient:
    """A TestClient for the FastAPI application."""
    return TestClient(app)
