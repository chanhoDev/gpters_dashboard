# Operations

## First-time setup
```bash
uv venv .venv
uv pip install -e . --python .venv/bin/python
./.venv/bin/python -m gpters_dashboard init-db --db data/gpters.sqlite3
```

## Crawl workflow
```bash
./.venv/bin/python -m gpters_dashboard sync \
  --db data/gpters.sqlite3 \
  --source-url https://example.com/gpters/22 \
  --cohort 22기
```

## Serve the dashboard
```bash
./.venv/bin/python -m gpters_dashboard serve --db data/gpters.sqlite3
```

## Notes
- The exact gpters source URL is user-configurable.
- Keep `maxPages` low for site experiments until the HTML shape is understood.
- The crawler stores sync runs separately so you can tell a bad crawl from a bad UI.
