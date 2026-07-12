# src/ module guide

## Purpose
- `src/gpters_dashboard/` holds the crawler, parser, storage, and HTTP server.
- Keep this package standard-library first so the project runs in a fresh checkout.

## Quick commands
```bash
python3 -m unittest discover -s tests -p 'test_*.py'
./.venv/bin/python -m gpters_dashboard sync --db data/gpters.sqlite3 --source-url https://example.com/gpters/22 --cohort 22기
```

## Important files
- `src/gpters_dashboard/parser.py` — HTML parsing and normalization
- `src/gpters_dashboard/storage.py` — SQLite schema and repositories
- `src/gpters_dashboard/service.py` — sync orchestration
- `src/gpters_dashboard/app.py` — JSON API + static dashboard server
- `src/gpters_dashboard/__main__.py` — CLI entrypoint

## Modification rules
- Parser changes require fixture updates under `tests/fixtures/`.
- Storage changes require a schema review and at least one repository test.
- API shape changes require a dashboard smoke test or manual browser verification.

## Hidden gotchas
- Dataclasses use `slots=True`, so use `dataclasses.asdict()` for JSON serialization.
- `python -m gpters_dashboard ...` works from the checkout because `sitecustomize.py` prepends `src/`.
- The dashboard server serves `web/` directly; keep asset names stable.
- **Why:** keeping the package stdlib-only makes the project easier to run in a clean agent sandbox.
- **Note:** external-site assumptions belong in fixtures and ADRs, not comments.
