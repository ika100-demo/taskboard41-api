---
spec_id: 001-create-and-list-tasks-in-memory
title: Create and list tasks in memory
status: done
priority: P1
shape: service-python
---

# 001 — Create and list tasks in memory

## Problem

The Task API offers only health and metrics endpoints today, so no client of the taskboard41 system can record or see a single task. Users need to capture a task with a title and, when it has one, a due date, and to see the tasks captured so far. Keeping them in memory gives clients a working API now, without deciding on storage first.

## Stories

As a taskboard user, I want to create a task with a title and an optional due date, so that I can record what I have to do.

As a taskboard user, I want to list all tasks created so far, so that I can see what is open and when it is due.

## Acceptance criteria

- **AC-001.1** Given a running service, when a client sends `POST /tasks` with the JSON body `{"title": "Buy milk", "due_date": "2027-01-15"}`, then the response is `201` with a JSON object holding a server-assigned non-empty string `id`, `"title": "Buy milk"` and `"due_date": "2027-01-15"`. (smoke)
- **AC-001.2** Given a running service, when a client sends `POST /tasks` with `{"title": "Call Anna"}` and no `due_date` (or `"due_date": null`), then the response is `201` and the task has `"due_date": null`.
- **AC-001.3** Given tasks created in the order A, B, C, when a client sends `GET /tasks`, then the response is `200` with a JSON array of exactly these tasks in creation order (A, B, C), each with the same `id`, `title` and `due_date` the create returned; with no task created, the array is `[]`. (smoke)
- **AC-001.4** Given a running service, when a client sends `POST /tasks` with a missing `title`, a non-string `title`, or a `title` that is empty or only whitespace, then the response is `422` and a following `GET /tasks` does not contain a new task.
- **AC-001.5** Given a running service, when a client sends `POST /tasks` with a `title` of 201 characters, then the response is `422` and no task is created; a `title` of exactly 200 characters is accepted with `201`.
- **AC-001.6** Given a running service, when a client sends `POST /tasks` with a `due_date` that is not a calendar date in the form `YYYY-MM-DD` (such as `"15.01.2027"`, `"2027-02-30"` or `"2027-01-15T10:00:00"`), then the response is `422` and no task is created.
- **AC-001.7** Given ids returned by several creates, when they are compared, then every task has a distinct `id`.

## Non-goals

- Persistence: tasks are lost when the service restarts, and each running instance holds its own tasks.
- Updating, completing or deleting tasks, and fetching a single task by id.
- Filtering, sorting options, search and pagination of the list.
- Users, ownership and authentication.
- Fields beyond `id`, `title` and `due_date` (description, status, priority, timestamps).

## Assumptions

- **A1** The endpoints are `POST /tasks` and `GET /tasks` with JSON bodies (other option: `/api/v1/tasks`; affects AC-001.1, AC-001.3).
- **A2** The `id` is a server-generated UUID string; clients cannot choose it (other option: incrementing integer; affects AC-001.1, AC-001.7).
- **A3** The title is stored as sent; it must contain at least one non-whitespace character and at most 200 characters (other option: trim surrounding whitespace before storing, or 500 characters; affects AC-001.4, AC-001.5).
- **A4** `due_date` is a date without time in ISO 8601 form `YYYY-MM-DD`; dates in the past are accepted (other option: full date-time with zone, or rejecting past dates; affects AC-001.1, AC-001.6).
- **A5** Validation errors use the framework's default `422` response body, which lists the failing field (other option: `400` with a custom error body; affects AC-001.4, AC-001.5, AC-001.6).
- **A6** The list returns tasks in creation order, oldest first, without a limit (other option: by due date, or newest first; affects AC-001.3).
- **A7** Unknown fields in the create body are ignored, not rejected (other option: `422` on unknown fields; affects AC-001.1).
- **A8** No limit on the number of tasks held in memory, since the store is a temporary step (other option: a cap such as 10 000 tasks with `507`/`409` when reached; affects AC-001.1).

## Open questions

None.

<!-- Priority levels (spec 196) for the product-manager's PRIORITY line: P0 an outage, data loss, a security problem, or something that blocks all other work; P1 a normal bug or feature; the fallback when nothing signals urgency; P2 cosmetic, a convenience, or something with an easy workaround. A reason is "P<n>: <phrase>", one of: P0: outage, data loss, security problem, blocks all other work; P1: normal bug or feature; P2: cosmetic, convenience, easy workaround. -->

## Changelog

- 2026-12-12 created
- 2026-12-12 priority P1 proposed: P1: normal bug or feature
- 2026-12-12 approved
- 2026-12-12 building
- 2026-12-12 done
