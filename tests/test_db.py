"""Unit tests for the Database helper (no Postgres needed)."""

import time

import pytest

from taskboard41_api.db import Database, StorageUnavailable


def test_missing_url_raises() -> None:
    with pytest.raises(StorageUnavailable):
        Database(None).ping()


def test_unreachable_raises_quickly_without_leaking_url(capsys: pytest.CaptureFixture[str]) -> None:
    url = "postgresql://taskboard:unused@127.0.0.1:1/taskboard"
    start = time.monotonic()
    with pytest.raises(StorageUnavailable):
        Database(url).ping()
    assert time.monotonic() - start < 5
    out = capsys.readouterr()
    assert "unused" not in out.out + out.err
