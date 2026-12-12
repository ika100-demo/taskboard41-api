# Verification — 001 Create and list tasks in memory

**Result:** pass
**Commit:** 6103526 · **Base:** 8428436 · **Trace:** 7/7 criteria named by tests (smoke: AC-001.1, AC-001.3)

| Criterion | Verdict | Tests | Implementation | Notes |
|---|---|---|---|---|
| AC-001.1 | met | `tests/test_tasks_acceptance.py::test_create_task_with_due_date`, `tests/test_smoke_tasks_ac_001_1.py::test_create_task_at_the_base_url` | `src/taskboard41_api/tasks/api.py:24`, `src/taskboard41_api/tasks/store.py:16`, `src/taskboard41_api/main.py:26` | asserts 201, non-empty string `id`, `title == "Buy milk"`, `due_date == "2027-01-15"` |
| AC-001.2 | met | `tests/test_tasks_acceptance.py::test_create_task_without_due_date` (absent and `null`) | `src/taskboard41_api/tasks/models.py:16`, `src/taskboard41_api/tasks/models.py:28` | asserts 201, key present and `None` |
| AC-001.3 | met | `tests/test_tasks_acceptance.py::test_list_tasks_in_creation_order`, `::test_list_tasks_empty_at_start`, `tests/test_smoke_tasks_ac_001_3.py` (both tests) | `src/taskboard41_api/tasks/api.py:32`, `src/taskboard41_api/tasks/store.py:21` | fresh store per test (`tests/conftest.py` autouse `task_store`), so `before == 0` and the slice compares the whole list to the create responses; empty list asserted `== []` |
| AC-001.4 | met | `tests/test_tasks_acceptance.py::test_invalid_title_rejected` (missing, 42, null, list, "", spaces, tab/newline) | `src/taskboard41_api/tasks/models.py:15`, `src/taskboard41_api/tasks/models.py:18` | asserts 422, `title` in `loc`, list ids unchanged |
| AC-001.5 | met | `tests/test_tasks_acceptance.py::test_title_length_limit` | `src/taskboard41_api/tasks/models.py:15` | 201 chars: 422 and nothing stored; 200 chars: 201 with title as sent |
| AC-001.6 | met | `tests/test_tasks_acceptance.py::test_invalid_due_date_rejected` (all three spec examples plus "", "tomorrow", integer) | `src/taskboard41_api/tasks/models.py:25` | asserts 422, `due_date` in `loc`, list ids unchanged |
| AC-001.7 | met | `tests/test_tasks_acceptance.py::test_ids_are_distinct` | `src/taskboard41_api/tasks/store.py:16` | 5 creates, 5 distinct ids; uuid4 per task |

## Non-goals

No persistence, no update/complete/delete/get-by-id routes, no filtering, sorting or pagination, no auth, and no fields beyond `id`, `title`, `due_date` (`src/taskboard41_api/tasks/models.py:38`). No template-owned layout touched; `main.py` only adds the router include, health/ready/ping/metrics unchanged. ✔

## Deviations from the plan

- `tests/test_tasks_acceptance.py`, `tests/test_smoke_tasks_ac_001_1.py`, `tests/test_smoke_tasks_ac_001_3.py` are in no task's `files`; acceptable: acceptance tests written from the criteria before the tasks (red-tests phase), unchanged since.
- `docs/specs/001-.../spec.md` status `approved` -> `building` and `design.md`/`plan.md` added; acceptable: spec workflow bookkeeping.
- `create_task` takes the store via `Annotated[TaskStore, Depends(get_task_store)]` and names the body `payload` instead of `body`; acceptable: same dependency and behaviour as the design signature.
- All tasks t1-t3 have `done: true`.

## Contract

Matches `design.md`: `POST /tasks` 201 / default FastAPI 422 with field in `loc`, `GET /tasks` 200 array oldest first, uuid4 ids, untrimmed title, strict `YYYY-MM-DD` before-validator, `extra="ignore"`. No `contract/<plan_id>.json` copy exists, so no provider contract cases apply. ✔

## Mutation check (report only)

11 of 12 mutants of the changed code were caught by the acceptance tests (92 %; spec 152, report only).

Survived (a test that names the criterion would fail if it checked this):
- `src/taskboard41_api/tasks/api.py:16 return value → None`
