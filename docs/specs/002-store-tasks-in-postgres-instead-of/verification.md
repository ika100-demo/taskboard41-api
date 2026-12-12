# Verification — 002 Store tasks in Postgres instead of memory

**Commit:** 6f3903d · **Base:** eba471e · **Trace:** 6/6 criteria named by tests (`tests/test_postgres_acceptance.py`)

| Criterion | Verdict | Tests | Implementation | Notes |
|---|---|---|---|---|
| AC-002.1 | met | `tests/test_postgres_acceptance.py::test_empty_database_creates_storage_itself` | `src/taskboard41_api/main.py:35` (lifespan `ensure_schema`), `src/taskboard41_api/tasks/store.py:31` (advisory lock + `CREATE TABLE IF NOT EXISTS`), `store.py:37` (lazy `_ensure`) | Fixture drops `tasks` first; without the table `SELECT` would fail and answer 503, so `200 []` proves the self-created storage. |
| AC-002.2 | met | `tests/test_postgres_acceptance.py::test_tasks_survive_new_process` | `src/taskboard41_api/tasks/store.py:44` (`INSERT ... RETURNING`), `store.py:57` (`ORDER BY seq`), `src/taskboard41_api/main.py:43` (`create_app`) | Asserts the second app's list equals exactly the three create responses (id, title, due_date, order). New process modelled by a fresh `create_app()` after the first app's lifespan ended (design seam). |
| AC-002.3 | met | `tests/test_postgres_acceptance.py::test_two_instances_share_tasks` | `src/taskboard41_api/tasks/store.py:60`, `src/taskboard41_api/tasks/api.py:14` (per-app store from `app.state`) | Interleaved creates on two apps; both lists equal `[t1, t2, t3]`, order from DB `seq`. |
| AC-002.4 | met | `tests/test_postgres_acceptance.py::test_invalid_input_422_nothing_stored` (11 cases: missing, null, non-string, empty, whitespace, >200, three bad `due_date`s) | `src/taskboard41_api/tasks/models.py:20` (blank + NUL check), FastAPI default 422 | Asserts 422, every `detail[]` item has `loc`/`type`/`msg`, the field in `loc`, and list equals `[keep]` both before and after a restarted app. |
| AC-002.5 | met | `tests/test_postgres_acceptance.py::test_unreachable_database_503`, `::test_hanging_database_503_within_5s`, `::test_recovery_after_outage_while_running` | `src/taskboard41_api/db.py:12-13,34-51` (3 s connect/statement/lock/tcp_user timeouts, `psycopg.Error` -> `StorageUnavailable`), `src/taskboard41_api/main.py:57-59` (503 handler), `main.py:61-68` (`/ready`), `main.py:52` (`/health` DB-free) | Asserts < 5 s and 503 on GET/POST `/tasks` and `/ready` for refused and hanging DB, exact body `{"detail": "Task storage unavailable"}` on both task endpoints, `/health` 200. |
| AC-002.6 | met | `tests/test_postgres_acceptance.py::test_recovery_after_outage_started_down`, `::test_recovery_after_outage_while_running` | `src/taskboard41_api/db.py:29` (fresh connection per use), `src/taskboard41_api/tasks/store.py:37` (schema retried until it succeeds), `src/taskboard41_api/main.py:36-39` (startup failure deferred) | Same app object across outage: `/ready` 200, `GET /tasks` 200, `POST /tasks` 201 after the proxy reopens, both for an API started while down and one that lost the DB while running. |

## Non-goals

The spec lists no non-goals. No code outside the storage, outage and readiness behaviour was added; no template-owned layout (the API has none) changed. ✔

## Deviations from the plan

- `db.py` timeouts are 3 s / 3000 ms instead of design.md's `CONNECT_TIMEOUT_S = 4`, `QUERY_TIMEOUT_MS = 4000` (commit 8f49d3d). Acceptable: the spec's Timeouts section says "at most 4 seconds"; 3 s keeps the 5 s bound with margin. design.md is now stale on these two constants.
- `tests/test_postgres_acceptance.py` and the acceptance-test part of `tests/conftest.py` are in no task's `files`. Acceptable: written by the acceptance-test step before the tasks (commits 70fc63c, f648d62).
- `.secrets.baseline.json` is in no task's `files`. Acceptable: refreshed by `devbox run secrets-baseline` for the test URLs (`# pragma: allowlist secret`); no real secret.
- `contract/001-...json`, `docs/adr/001-postgres-task-storage.md`, `docs/adr/README.md`, `docs/backlog.md`, the spec/design/plan docs: written by the spec and plan steps, not by tasks. Acceptable.
- `src/taskboard41_api/tasks/__init__.py` is listed in t5 but unchanged. Acceptable: its exported names did not change.
- `docs/backlog.md` shows status `approved` while spec.md says `building`. Acceptable: the generated index is refreshed by `cplat spec index`.
- Plan t4 was merged into t5; every task (t1, t2, t3, t5) has `done: true`. ✔

## Contract

Paths, fields, 422 body and rules are unchanged from spec 001 (contract rules title-required/min/max untouched; NUL in title now `422 value_error`, as design.md states). `503 {"detail": "Task storage unavailable"}` on both task endpoints, `/ready` `200 {"status":"ready"}` / `503 {"status":"unavailable"}`, `/health` DB-free: match spec and design.md. Only `DATABASE_URL` is read (`main.py:46`), never logged (`db.py:50` logs the error class only). ✔

## Unresolved test-review findings

None: the test review reported 2 findings (fixture 1, criterion 1), resolved in commit f648d62; no unresolved lines.

**Result:** pass

## Mutation check (report only)

3 of 20 mutants tested in 90 s (time budget of 90 s, `--budget`); the score covers the tested ones.

0 of 3 mutants of the changed code were caught by the acceptance tests (0 %; spec 152, report only).

Survived (a test that names the criterion would fail if it checked this):
- `src/taskboard41_api/db.py:12 3 → 4`
- `src/taskboard41_api/db.py:13 3000 → 3001`
- `src/taskboard41_api/db.py:41 1 → 2`
