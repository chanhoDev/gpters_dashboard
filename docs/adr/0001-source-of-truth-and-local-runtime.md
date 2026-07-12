# ADR 0001: Source of truth and local runtime

## Status
Accepted

## Context
The project needs to run from a checkout, be testable without external services, and keep the crawler, storage, and dashboard loosely coupled.

## Decision
- Use a standard-library Python application with SQLite.
- Keep HTML fixtures under `tests/fixtures/` as the parser source of truth.
- Serve the browser UI from `web/` while exposing only JSON APIs from the backend.

## Consequences
- The project is easy to run in a fresh environment.
- Parser changes are validated by tests instead of manual inspection.
- The UI does not depend on direct database access.
