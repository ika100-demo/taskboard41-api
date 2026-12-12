# ADR-001: Postgres task storage

**Status:** Proposed (2026-12-12)

## Context

Spec 002 moves task storage from memory to Postgres, so tasks survive restarts and are shared by all instances. The service needs a driver, a way to create the schema, and recovery after a database outage without a restart.

## Decision

Tasks are stored in Postgres via psycopg 3, one short-lived connection per request, schema created by the API with idempotent DDL (no migration tool)

## Consequences

- Easier: no restart or pool reconnect logic after an outage; the Dockerfile stays unchanged (the binary wheel brings libpq); two instances starting together do not race (advisory lock around the DDL).
- Harder: one connect per request; a schema change needs a migration tool, which gets its own ADR. A pool (`psycopg_pool`) can replace `Database.connection()` without touching callers.
- Details: `docs/specs/002-store-tasks-in-postgres-instead-of/design.md`.
