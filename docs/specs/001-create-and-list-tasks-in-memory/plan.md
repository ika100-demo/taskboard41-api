---
spec_id: 001-create-and-list-tasks-in-memory
shape: service-python
spec_hash: ec9b1bb36a09
summary: In-memory POST /tasks and GET /tasks with title and optional due date validation
tasks:
  - id: t1
    title: Add Task models with request validation
    files: [src/taskboard41_api/tasks/models.py, tests/test_task_models.py]
    covers: [AC-001.1, AC-001.2, AC-001.4, AC-001.5, AC-001.6]
    parallel_safe: true
    depends_on: []
    done: true
  - id: t2
    title: Add thread-safe in-memory TaskStore
    files: [src/taskboard41_api/tasks/store.py, tests/test_task_store.py]
    covers: [AC-001.3, AC-001.7]
    parallel_safe: true
    depends_on: [t1]
    done: true
  - id: t3
    title: Expose POST /tasks and GET /tasks and wire them into the app
    files: [src/taskboard41_api/tasks/api.py, src/taskboard41_api/tasks/__init__.py, src/taskboard41_api/main.py, tests/conftest.py]
    covers: [AC-001.1, AC-001.2, AC-001.3, AC-001.4, AC-001.5, AC-001.6, AC-001.7]
    parallel_safe: false
    depends_on: [t1, t2]
    done: true
---

# Plan — 001 Create and list tasks in memory

See [design.md](design.md) for the contract, signatures and test-isolation fixture.

## t1 — Add Task models with request validation

**Files:** src/taskboard41_api/tasks/models.py, tests/test_task_models.py
**Covers:** AC-001.1, AC-001.2, AC-001.4, AC-001.5, AC-001.6
**Goal:** Define `TaskCreate` and `Task` exactly as in design.md, so every invalid create body fails validation before it reaches the store.

**Implementation notes:**
- `title: StrictStr` with `max_length=200`; an after-validator raises `ValueError` when `title.strip() == ""`; keep the value untrimmed.
- `due_date: date | None = None` with a `mode="before"` validator: `None` passes; a `str` must match `^\d{4}-\d{2}-\d{2}$` and parse with `date.fromisoformat`; every other type or string raises `ValueError` (rejects `"15.01.2027"`, `"2027-02-30"`, `"2027-01-15T10:00:00"`, integers).
- `model_config = ConfigDict(extra="ignore")`.
- `Task(id: str, title: str, due_date: date | None)` serializes `due_date` as `YYYY-MM-DD` or `null`.
- Do not create `tasks/__init__.py` here (t3 owns it); the package imports as a namespace package until then, and unit tests import `taskboard41_api.tasks.models` directly.
- Unit tests: 200 vs 201 characters, whitespace-only, non-string title, each bad `due_date` example, `null` and absent `due_date`, unknown field ignored.

**Done when:** `devbox run test-fast` passes the new unit tests and `devbox run quality` is clean.

## t2 — Add thread-safe in-memory TaskStore

**Files:** src/taskboard41_api/tasks/store.py, tests/test_task_store.py
**Covers:** AC-001.3, AC-001.7
**Goal:** Hold tasks in creation order in process memory, assigning each a distinct UUID id.

**Implementation notes:**
- `TaskStore.add(title, due_date) -> Task`: `id = str(uuid.uuid4())`, append under a `threading.Lock`, return the `Task` (imported from t1's `models.py`).
- `TaskStore.list() -> list[Task]`: return a copy taken under the lock, oldest first.
- No size cap (A8), no env config.
- Unit tests: empty store lists `[]`; order A, B, C preserved; ids distinct across many adds; returned list is a copy.

**Done when:** `devbox run test-fast` passes the new unit tests and `devbox run quality` is clean.

## t3 — Expose POST /tasks and GET /tasks and wire them into the app

**Files:** src/taskboard41_api/tasks/api.py, src/taskboard41_api/tasks/__init__.py, src/taskboard41_api/main.py, tests/conftest.py
**Covers:** AC-001.1, AC-001.2, AC-001.3, AC-001.4, AC-001.5, AC-001.6, AC-001.7
**Goal:** Serve the contract in design.md from the running app.

**Implementation notes:**
- `api.py`: module-level `_store = TaskStore()`; `get_task_store()` returns it; `router = APIRouter(tags=["tasks"])` with `POST /tasks` (`status_code=201`, `response_model=Task`) and `GET /tasks` (`response_model=list[Task]`), both sync and taking the store via `Depends(get_task_store)`.
- `tasks/__init__.py`: re-export `router`, `get_task_store`, `TaskStore`, `Task`, `TaskCreate`.
- `main.py`: `app.include_router(tasks.router)` after the middleware setup; health, ready, ping and metrics stay unchanged.
- `tests/conftest.py`: add the autouse `task_store` fixture from design.md (fresh `TaskStore`, `app.dependency_overrides[get_task_store]`, override removed on teardown); keep the existing `client` fixture.
- Log one structured `task_created` event with the `id` (never the title) via structlog.

**Done when:** all acceptance tests for AC-001.1 to AC-001.7 pass, and `devbox run ci` is green.
