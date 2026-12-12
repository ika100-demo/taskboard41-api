"""Smoke tests for AC-001.3: listing tasks."""

from __future__ import annotations

import json
import urllib.request
import uuid

import pytest


def _get_tasks(base: str) -> list[dict]:
    with urllib.request.urlopen(base + "/tasks", timeout=10) as response:
        assert response.status == 200
        return json.load(response)


@pytest.mark.smoke
def test_list_tasks_returns_array_at_the_base_url(smoke_base_url: str) -> None:  # AC-001.3
    assert isinstance(_get_tasks(smoke_base_url), list)


@pytest.mark.smoke
@pytest.mark.writes
def test_list_tasks_keeps_creation_order_at_the_base_url(smoke_base_url: str) -> None:  # AC-001.3
    titles = [f"smoke-{uuid.uuid4()}" for _ in range(3)]
    created = []
    for title in titles:
        request = urllib.request.Request(
            smoke_base_url + "/tasks",
            data=json.dumps({"title": title}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=10) as response:
            assert response.status == 201
            created.append(json.load(response))
    listed = [t for t in _get_tasks(smoke_base_url) if t["title"] in titles]
    assert listed == created
