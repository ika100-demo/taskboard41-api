# Architecture decision records

| ADR | Decision |
|---|---|
| [001](001-postgres-task-storage.md) | Tasks are stored in Postgres via psycopg 3, one short-lived connection per request, schema created by the API with idempotent DDL (no migration tool) |
