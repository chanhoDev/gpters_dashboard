# gpters-case-dashboard architecture

## Overview
The project intentionally keeps three runtime layers separate:

1. **Crawler + parser** — converts gpters HTML into normalized records.
2. **Storage** — persists canonical case posts and sync runs in SQLite.
3. **Dashboard** — reads the HTTP API and renders the browser UI.

## Runtime flow
```mermaid
flowchart LR
  UI[web/index.html + app.js] --> API[src/gpters_dashboard/app.py]
  API --> SVC[src/gpters_dashboard/service.py]
  SVC --> PARSER[src/gpters_dashboard/parser.py]
  SVC --> FETCHER[src/gpters_dashboard/fetcher.py]
  SVC --> DB[(SQLite)]
  TESTS[tests/fixtures + unittest] --> PARSER
  TESTS --> SVC
  DOCS[docs/ADR + docs/OPERATIONS] --> API
  DOCS --> PARSER
```

## Module responsibilities
### `src/gpters_dashboard/`
- `parser.py` extracts list/detail content and computes content hashes.
- `bettermode.py` handles the live gpters GraphQL crawl for `https://www.gpters.org/ai-study-post`.
- `storage.py` owns schema creation, upsert, and sync history.
- `service.py` orchestrates crawl, filtering, source discovery, and result accounting.
- `app.py` exposes `/api/posts`, `/api/sync`, `/api/sync/runs`, and static assets.
- `/api/posts` enriches posts with `category` and `one_line_summary` for the grouped list UI.
- `/api/gpters/login`, `/api/gpters/session`, and `/api/gpters/logout` provide an in-memory GPTers login session without returning the member access token to browser JavaScript.
- GPTers authentication is presented on the standalone `/login.html` page. The dashboard sidebar contains no login form; its top bar shows either a login link or, only for an authenticated session, the member name and logout button.
- Kakao login starts at `/api/gpters/kakao/start`, uses GPTers' configured OAuth2 SSO to reach the GPTers portal Kakao login, verifies the OAuth `state` in an HttpOnly `SameSite=Lax` cookie, and exchanges the callback code at `/api/gpters/kakao/callback` for the same server-side member session used by password login.
- `/api/posts/{id}/source-comments` writes an authenticated reply to the original GPTers post; `/api/posts/{id}/comments` remains the dashboard-only comment path.
- GPTers passwords are exchanged directly for a Bettermode member token and are never persisted. Session identifiers are random HttpOnly cookies and server-side tokens expire from memory after eight hours.
- `__main__.py` provides the CLI entrypoint.

### `web/`
- Search, filter, and sync controls live here.
- The UI never touches SQLite directly.
- The UI keeps source URL entry visible because source URLs are user-configured.

### `tests/`
- Fixture HTML is the contract for parser behavior.
- Storage tests protect upsert, query filters, and sync-run persistence.
- Service tests protect end-to-end filtering, crawl selection, and source discovery.

### `docs/`
- ADRs explain why the repo uses a standalone checkout + SQLite + thin dashboard.
- Operations docs capture the local runbook.
- Verification docs capture the minimum command set for agents and humans.

## Common change patterns
| Change | Usually touches |
|---|---|
| New parser field | `parser.py`, `tests/fixtures/*`, `tests/test_parser.py` |
| New stored column | `storage.py`, `tests/test_storage.py`, ADR update |
| Search/filter tweak | `storage.py`, `app.py`, `web/app.js`, `tests/test_storage.py` |
| API response shape | `app.py`, `web/app.js`, smoke test |
| UI layout tweak | `web/index.html`, `web/styles.css`, `web/app.js` |
| Source-site structure change | fixture, parser, service, and docs |

## Verification gates
- `python3 scripts/check_context_paths.py`
- `python3 -m unittest discover -s tests -p 'test_*.py'`
- `./.venv/bin/python -m gpters_dashboard discover-source ...` to tune collection URLs
- `./.venv/bin/python -m gpters_dashboard sync ...` against a fixture server

## Freshness rule
If the source site changes, update the fixture and docs in the same PR; otherwise the repo drifts from reality.
