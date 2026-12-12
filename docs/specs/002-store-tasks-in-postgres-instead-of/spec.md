---
spec_id: 002-store-tasks-in-postgres-instead-of
title: Store tasks in Postgres instead of memory
status: done
priority: P1
shape: service-python
parent: ika100-demo/taskboard41-gitops:001-persistent-tasks-in-postgres-viewed-and
---

# 002 — Store tasks in Postgres instead of memory

## Problem

The Task API of taskboard41 keeps tasks in memory: every restart or redeploy of the API loses all tasks, and two running API instances each hold different tasks. The web UI has no task features yet, so people can only reach tasks through raw HTTP calls. Storing tasks in a Postgres database of the system and offering a page to see and create them turns taskboard41 into something people can actually use.

## System context

Slice of the system plan `001-persistent-tasks-in-postgres-viewed-and` in `ika100-demo/taskboard41-gitops` for `taskboard41-api` (service-python). The system criteria and the contract below are binding: every criterion of this spec implements one of them and names it: `(system AC-<NNN>.<n>)`.

### System criteria

- **AC-001.1** Given tasks A, B and C created through `POST /tasks`, when every API instance has been restarted (or the API redeployed with a new image), then `GET /tasks` returns `200` with exactly A, B and C in creation order, each with the same `id`, `title` and `due_date` the create returned.
- **AC-001.2** Given the API running with 2 instances, when a task is created through `POST /tasks`, then every following `GET /tasks` contains it, whichever instance answers.
- **AC-001.3** Given the system running, when a client sends `POST /tasks` with invalid input (missing, empty or whitespace-only `title`, a `title` over 200 characters, or a `due_date` not in the form `YYYY-MM-DD`), then the response is `422` as before and no task is stored, also not after a restart of the API. (guard)
- **AC-001.7** Given the database is unreachable, when a client calls `GET /tasks` or `POST /tasks`, then the API answers `503` with a JSON body `{"detail": "Task storage unavailable"}` within 5 seconds and `/ready` answers a non-`200` status; once the database is reachable again, both endpoints work without restarting the API.

### Contract

Provider: `taskboard41-api`, reached in the cluster at `http://taskboard41-api` (env `TASKBOARD41_API_URL` of `taskboard41-web`). Consumer: `taskboard41-web` (server side only). JSON bodies, `Content-Type: application/json`. The paths, fields and validation are those of taskboard41-api spec 001, unchanged; new is only the `503` outage answer and the readiness behaviour.

**Task object**

| field | type | notes |
|---|---|---|
| `id` | string | server-generated UUID, never chosen by the client |
| `title` | string | stored as sent (not trimmed), 1 to 200 characters, at least one non-whitespace character |
| `due_date` | string or null | calendar date `YYYY-MM-DD`; past dates allowed; `null` when none |

**`GET /tasks`**

- `200`: JSON array of task objects in creation order, oldest first, no limit; `[]` when there is none.
- `503`: `{"detail": "Task storage unavailable"}` when the database is unreachable, answered within 5 seconds.

**`POST /tasks`**

- Request: `{"title": string, "due_date": "YYYY-MM-DD" | null}`; `due_date` may be omitted (same as `null`); unknown fields are ignored.
- `201`: the created task object.
- `422`: validation error (see Errors); nothing is stored.
- `503`: `{"detail": "Task storage unavailable"}` when the database is unreachable, answered within 5 seconds; nothing is stored.

**Probes of the API**

- `GET /health`: `200` while the process runs, independent of the database.
- `GET /ready`: `200` when the database answers, `503` while it does not; it turns `200` again by itself once the database is back.

**Probes of the web UI**

- `GET /api/health` and `GET /api/ready`: `200` independent of the API, so the page stays reachable during an API outage.

No events.

### Rules

```yaml
rules:
  - id: title-required
    endpoint: POST /tasks
    field: title
    kind: required
    value: true
    code: missing
    provider: taskboard41-api
    consumers: [taskboard41-web]
  - id: title-min
    endpoint: POST /tasks
    field: title
    kind: min_length
    value: 1
    code: value_error
    provider: taskboard41-api
    consumers: [taskboard41-web]
  - id: title-max
    endpoint: POST /tasks
    field: title
    kind: max_length
    value: 200
    code: string_too_long
    provider: taskboard41-api
    consumers: [taskboard41-web]
```

Rules no tool checks:

- A `title` of only whitespace is rejected like an empty one (`422`, type `value_error`); the web form rejects it before sending.
- A non-string `title` is rejected with `422` (type `string_type`); the web form always sends a string.
- `due_date` must be a calendar date in the form `YYYY-MM-DD` (`"2027-02-30"`, `"15.01.2027"` and date-times are `422`, type `value_error`); the web form sends the value of the browser's date input (`YYYY-MM-DD`) or `null` when no date is picked, never an empty string.

### Errors

`service-python` provider:

```yaml
errors:
  status: 422
  body: {list: detail, field: loc, rule: type, message: msg}
  unlisted: {message: "The task could not be saved. Please try again."}
  shown: {taskboard41-web: fixed}
```

The `422` body is FastAPI's default: `{"detail": [{"loc": ["body", "title"], "type": "<code>", "msg": "<text>"}]}`. The web UI keeps its own text: any `422` on `POST /tasks` shows "Title is required (1 to 200 characters)" next to the title field and keeps the entered values.

Storage outage: `503` with `{"detail": "Task storage unavailable"}` on both endpoints.

A response the contract does not list (any other status, a body that is not the documented JSON, a refused connection or a timeout) is treated like the `503`: on the list the web UI shows "Tasks could not be loaded. Please try again.", on the create form "The task could not be saved. Please try again." while keeping the entered values; it never renders an error page and never retries on its own. The web UI logs the status (or the connection error) through `@/lib/logger`, never the request body.

### Timeouts

- API to Postgres: connecting and each query give up after at most 4 seconds, so `GET /tasks` and `POST /tasks` answer `503` within 5 seconds while the database is unreachable or hangs. The API keeps no broken connection: after an outage the next request reconnects, without a restart. `/ready` checks the database with the same limit.
- Web server to API, `GET /tasks` (page load) and `POST /tasks` (form submit): 6 seconds each (above the API's 5-second outage answer, so the web UI sees the `503` rather than its own timeout). On timeout, refused connection or `503` the web UI shows the messages above. A `POST /tasks` that timed out may still have stored the task; the next page load shows it, and the web UI does not resend on its own.

### Contract rules

Copy: `contract/001-persistent-tasks-in-postgres-viewed-and.json`, from plan `001-persistent-tasks-in-postgres-viewed-and` at `ika100-demo/taskboard41-gitops@a25b206`. The repo's contract check reads it.

| Rule | Endpoint | Field | Kind | Value | Status | Code | Role |
|---|---|---|---|---|---|---|---|
| title-max | POST /tasks | title | max_length | 200 | 422 | string_too_long | provider |
| title-min | POST /tasks | title | min_length | 1 | 422 | value_error | provider |
| title-required | POST /tasks | title | required | True | 422 | missing | provider |

Errors: status 422; body `detail[]` of objects with `loc`, `type`, `msg`; the message shown: the provider's message at the field; responses the contract does not list: show "The task could not be saved. Please try again.".

### Provided by the system

The gitops part of this plan wires these for this repo; rely on them, do not ask for them again:

- resource `postgres`: env `DATABASE_URL`, `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGPASSWORD`

### Notes for this repo

Connection settings come only from DATABASE_URL (PG* variables are also set by the platform); no secret in the repo.
Creation order must come from the database (a sequence column), not from instance clocks, because two instances write.
Keep ids as server-generated UUID strings. Tests need a real Postgres (testcontainers or a devbox service);
override the contract fixtures in tests/conftest.py so tests/test_contract.py runs against it.

## Stories

<!-- As a <persona>, I want <goal>, so that <benefit>. -->

## Acceptance criteria

- **AC-002.1** Given an empty Postgres database reachable through DATABASE_URL, when the API starts, then it creates its task storage itself without a manual step and GET /tasks returns 200 with [] (system AC-001.1)
- **AC-002.2** Given tasks A, B and C created through POST /tasks, when the API process is stopped and a new process is started against the same database, then GET /tasks returns 200 with exactly A, B and C in creation order, each with the id, title and due_date the create returned (system AC-001.1)
- **AC-002.3** Given two API instances connected to the same database, when a task is created through POST /tasks on one of them, then GET /tasks on either instance contains it, in creation order after the tasks created before it (system AC-001.2)
- **AC-002.4** Given a running API, when a client sends POST /tasks with a missing, non-string, empty or whitespace-only title, a title over 200 characters, or a due_date that is not a calendar date in the form YYYY-MM-DD, then the response is 422 with the default validation body (detail[].loc, detail[].type, detail[].msg) and no task is stored, also not in GET /tasks after a restart of the API (system AC-001.3)
- **AC-002.5** Given the database is unreachable, when a client calls GET /tasks or POST /tasks, then the API answers 503 with the JSON body {"detail": "Task storage unavailable"} within 5 seconds, GET /ready answers 503 and GET /health keeps answering 200 (system AC-001.7)
- **AC-002.6** Given the database was unreachable (also when the API started), when it becomes reachable again, then GET /tasks answers 200, POST /tasks answers 201 and GET /ready answers 200 without restarting the API (system AC-001.7)

## Non-goals

## Assumptions

<!-- Spec 149: decisions taken by default, approved with the spec. One bullet each: - **A1** <the decision> (other option: <…>; affects AC-…). A revised one is struck through (~~…~~), never deleted. -->

## Open questions

<!-- Only what may not be decided by default (spec 149): security or access, money, destroying or migrating data, or a request too ambiguous to build. Approval is refused while any is open. Strike answered ones (~~…~~) and fold the answer into the criteria. -->

<!-- Priority levels (spec 196) for the product-manager's PRIORITY line: P0 an outage, data loss, a security problem, or something that blocks all other work; P1 a normal bug or feature; the fallback when nothing signals urgency; P2 cosmetic, a convenience, or something with an easy workaround. A reason is "P<n>: <phrase>", one of: P0: outage, data loss, security problem, blocks all other work; P1: normal bug or feature; P2: cosmetic, convenience, easy workaround. -->

## Changelog

- 2026-12-12 created from the system plan, with its criteria (spec 147)
- 2026-12-12 approved
- 2026-12-12 building
- 2026-12-12 done
