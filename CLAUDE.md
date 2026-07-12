# gpters-case-dashboard

## Purpose
- This repository is a standalone Git project for crawling gpters 22기 case studies and showing them in a dashboard.
- The source-of-truth split is deliberate: `tests/fixtures/` pins parser expectations, `src/` contains runtime code, and `web/` is a thin UI.

## Module map
```mermaid
flowchart LR
  readme[README.md] --> src[src/gpters_dashboard]
  readme --> tests[tests]
  readme --> web[web]
  readme --> docs[docs]
  readme --> scripts[scripts]
  readme --> evals[evals]

  src --> tests
  src --> web
  tests --> src
  docs --> src
  docs --> tests
  scripts --> docs
  evals --> tests
```

## Quick commands
```bash
python3 scripts/check_context_paths.py
python3 -m unittest discover -s tests -p 'test_*.py'
./.venv/bin/python -m gpters_dashboard sync --db data/gpters.sqlite3 --source-url https://example.com/gpters/22 --cohort 22기
./.venv/bin/python -m gpters_dashboard serve --db data/gpters.sqlite3
```

## Key files
- `src/gpters_dashboard/parser.py`
- `src/gpters_dashboard/storage.py`
- `src/gpters_dashboard/service.py`
- `src/gpters_dashboard/app.py`
- `web/app.js`
- `tests/test_parser.py`
- `tests/test_service.py`
- `docs/ARCHITECTURE.md`

## Hidden rules / gotchas
- Use `sitecustomize.py` for checkout execution, not a manual `PYTHONPATH` dance.
- The CLI and API are the only supported sync entrypoints.
- `scripts/check_context_paths.py` is the minimal validation gate used by CI and hooks.
- If the gpters HTML structure changes, update fixtures and parser together.
