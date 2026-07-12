# Project memory

- This project is a **separate Git repository**, not part of another monorepo.
- It uses a **src/** layout with `sitecustomize.py` so checkout runs work without installation.
- The crawler is intentionally configurable because the exact gpters URL/structure may change.
- Fixtures under `tests/fixtures/` are the source of truth for parser expectations.
- SQLite is the local persistence layer; the web dashboard reads only through the HTTP API.
- **Common modification patterns**
  - Parser change: update fixture HTML, parser selectors, and `tests/test_parser.py`.
  - Storage change: update `storage.py`, schema, and `tests/test_storage.py`.
  - UI change: update `web/index.html`, `web/app.js`, and `web/styles.css` together.
  - Sync change: update `service.py`, `app.py`, and the smoke eval.
  - Search change: update `storage.py`, `app.py`, `web/app.js`, and the verification docs together.
