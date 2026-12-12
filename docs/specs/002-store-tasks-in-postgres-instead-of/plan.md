---
spec_id: 002-store-tasks-in-postgres-instead-of
shape: service-python
spec_hash: dec20dd3a118
summary: Persist tasks in Postgres via DATABASE_URL with self-created schema, 503 on outage and a database-backed readiness
  probe
tasks:
- id: t1
  title: Add psycopg and testcontainers dependencies
  files: [pyproject.toml, uv.lock]
  covers: []
  parallel_safe: true
  depends_on: []
  done: true
- id: t3
  title: Reject titles containing NUL in the request model
  files: [src/taskboard41_api/tasks/models.py, tests/test_task_models.py]
  covers: [AC-002.4]
  parallel_safe: true
  depends_on: []
  done: true
- id: t2
  title: Add Database connection helper with timeouts and StorageUnavailable
  files: [src/taskboard41_api/db.py, tests/test_db.py, docs/env-vars.md]
  covers: [AC-002.5, AC-002.6]
  parallel_safe: true
  depends_on: [t1]
  done: true
- id: t5
  title: Answer 503 on storage outage and check the database in /ready
  files: [src/taskboard41_api/main.py, tests/test_storage_outage.py, src/taskboard41_api/tasks/store.py, src/taskboard41_api/tasks/api.py,
    src/taskboard41_api/tasks/__init__.py, tests/conftest.py, tests/test_task_store.py]
  covers: [AC-002.5, AC-002.6, AC-002.1, AC-002.2, AC-002.3, AC-002.4]
  parallel_safe: false
  depends_on: [t1, t2]
  done: true
---

# Plan — 002 Store tasks in Postgres instead of memory

See [design.md](design.md) for the decisions, signatures, test seams, contract and table.

## t1 — Add psycopg and testcontainers dependencies

**Files:** pyproject.toml, uv.lock
**Covers:** none (manifests only)
**Goal:** Make the Postgres driver and the test container library available before any code imports them.

**Implementation notes:**
- Runtime dependency `psycopg[binary]>=3.2` in `[project].dependencies`.
- Dev extra `testcontainers[postgres]>=4.8` in `[project.optional-dependencies].dev`.
- Regenerate `uv.lock` through the devbox shell's `uv sync --all-extras` (the init hook), never `uv add` or `pip` directly; then run `devbox run audit`.

**Done when:** `devbox run audit` and `devbox run test-fast` pass (no behaviour change yet).

## t3 — Reject titles containing NUL in the request model

**Files:** src/taskboard41_api/tasks/models.py, tests/test_task_models.py
**Covers:** AC-002.4
**Goal:** A title Postgres cannot store is a `422`, not a `500`.

**Implementation notes:**
- Extend the existing `_title_not_blank` after-validator (or add one next to it): `"\x00" in value` raises `ValueError("title must not contain NUL characters")`, so the type is `value_error` and `loc` is `["body", "title"]`.
- Every other rule stays exactly as today (contract rules title-required, title-min, title-max untouched).
- Unit test: `TaskCreate(title="a\x00b")` raises `ValidationError` with type `value_error`.

**Done when:** `devbox run test-fast` passes and `devbox run quality` is clean.

## t2 — Add Database connection helper with timeouts and StorageUnavailable

**Files:** src/taskboard41_api/db.py, tests/test_db.py, docs/env-vars.md
**Covers:** AC-002.5, AC-002.6
**Goal:** One place that opens a fresh, time-limited Postgres connection per use and turns every driver failure into `StorageUnavailable`.

**Implementation notes:**
- `StorageUnavailable(Exception)`, `Database(url: str | None)`, `Database.connection()` context manager and `Database.ping()` exactly as in design.md.
- Connect with `connect_timeout=4`, `options="-c statement_timeout=4000 -c lock_timeout=4000"`, `tcp_user_timeout=4000`, keepalives on; a missing URL raises `StorageUnavailable` without connecting.
- Catch `psycopg.Error` raised while connecting or inside the `with` block; log `storage_unavailable` at warning with `error=type(exc).__name__` only (never the URL or a message that may contain it); `raise StorageUnavailable(...) from exc`.
- No pool, no cached connection: each `connection()` opens and closes its own.
- Unit tests (no Postgres needed): `Database(None).ping()` raises; `Database("postgresql://taskboard:unused@127.0.0.1:1/taskboard").ping()` raises `StorageUnavailable` in under 5 s.
- `docs/env-vars.md`: new "Storage" section with `DATABASE_URL` (no default; required; provided by the system's `postgres` resource; the `PG*` variables are not read).

**Done when:** `devbox run test-fast` passes the new unit tests and `devbox run quality` is clean.

## t5 — Answer 503 on storage outage and check the database in /ready

**Files:** src/taskboard41_api/main.py, tests/test_storage_outage.py, src/taskboard41_api/tasks/store.py, src/taskboard41_api/tasks/api.py, src/taskboard41_api/tasks/__init__.py, tests/conftest.py, tests/test_task_store.py
**Covers:** AC-002.5, AC-002.6, AC-002.1, AC-002.2, AC-002.3, AC-002.4
**Goal:** An unreachable database yields the contract's `503` answers within 5 seconds, and everything recovers by itself.

**Implementation notes:**
- In `create_app()`: `app.add_exception_handler(StorageUnavailable, ...)` returning `JSONResponse(status_code=503, content={"detail": "Task storage unavailable"})`.
- `/ready`: call `request.app.state.task_store.ping()`; `200 {"status": "ready"}` on success, `503 {"status": "unavailable"}` on `StorageUnavailable`. `/health` stays database-free.
- Unit tests in `tests/test_storage_outage.py`: with `DATABASE_URL` set to the refused URL from design.md, `create_app()` builds, `GET /tasks`, `POST /tasks` and `GET /ready` answer `503` with the documented bodies in under 5 s each, `GET /health` answers `200`.

**Done when:** acceptance tests for AC-002.5 and AC-002.6 pass, and `devbox run ci` is green.

**Merged from t4 — Store tasks in Postgres and build the app with create_app** (t4 acceptance tests for AC-002.5/6 fail only until t5 adds the 503 handler and /ready check; plan split was a mistake):

**Files:** src/taskboard41_api/tasks/store.py, src/taskboard41_api/tasks/api.py, src/taskboard41_api/tasks/__init__.py, src/taskboard41_api/main.py, tests/conftest.py, tests/test_task_store.py
**Covers:** AC-002.1, AC-002.2, AC-002.3, AC-002.4, AC-002.6
**Goal:** Tasks live in the `tasks` table; every app instance built by `create_app()` reads and writes the same database, and creates the table itself.

**Implementation notes:**
- `store.py`: replace the in-memory class with `TaskStore(db: Database)` per design.md; `ensure_schema()` runs `SELECT pg_advisory_xact_lock(4141002)` then the `CREATE TABLE IF NOT EXISTS` of design.md in one transaction and sets `_schema_ready`; `add`/`list` call `_ensure()` first (lock-guarded, so a store whose startup attempt failed creates the table on the first request after recovery).
- `add`: `id = uuid.uuid4()`, `INSERT ... RETURNING id, title, due_date`, return `Task(id=str(id), ...)`. `list`: `SELECT id, title, due_date FROM tasks ORDER BY seq`. Parameterised queries only.
- `api.py`: drop the module-level `_store`; `get_task_store(request: Request) -> TaskStore` returns `request.app.state.task_store`; endpoints and the `task_created` log stay.
- `tasks/__init__.py`: same exported names.
- `main.py`: `create_app()` builds the FastAPI app as today (middleware, OTel, router, `/health`, `/ready`, `/ping`, `/metrics`), sets `app.state.task_store = TaskStore(Database(os.environ.get("DATABASE_URL")))` and a lifespan that calls `ensure_schema()` and logs `schema_deferred` on `StorageUnavailable`; `app = create_app()` at module level. Logging/tracing configuration stays module-level (once). `/ready` and the 503 handler are t5.
- `tests/conftest.py`: session fixture `postgres_url` (`TEST_DATABASE_URL` if set, else testcontainers `PostgresContainer("postgres:16-alpine")`, URL via `get_connection_url(driver=None)` so it is a plain `postgresql://` URL); autouse function fixture `task_store` that, unless the test carries the `smoke` marker (then it yields `None` and never starts a container), drops the `tasks` table, sets the module `app.state.task_store` to a fresh `TaskStore(Database(postgres_url))`, yields it and restores the previous store. Keep the `client` fixture. No contract fixture override (design.md Decisions).
- `tests/test_task_store.py`: rewrite against `postgres_url`: empty `list()` creates the table and returns `[]`; A, B, C order kept across two `TaskStore` instances on one database; returned fields round-trip; ids distinct.

**Done when:** acceptance tests for AC-002.1 to AC-002.4 and the spec 001 acceptance tests, `tests/test_contract.py` and `tests/test_health.py` pass against Postgres, and `devbox run quality` is clean.

