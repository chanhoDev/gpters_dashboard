# Operations

## First-time setup
```bash
uv venv .venv
uv pip install -e . --python .venv/bin/python
./.venv/bin/python -m gpters_dashboard init-db --db data/gpters.sqlite3
```

## Confirmed source URL
The tested 22기 사례글 source is:

```text
https://www.gpters.org/ai-study-post
```

## Crawl workflow
The default command is incremental. It checks the newest page of each 22기 category tag and stops pagination for that tag at the first page containing no new or changed records.

```bash
./.venv/bin/python -m gpters_dashboard sync \
  --db data/gpters.sqlite3 \
  --source-url https://www.gpters.org/ai-study-post \
  --cohort 22기
```

Force a complete audit crawl when needed:

```bash
./.venv/bin/python -m gpters_dashboard sync \
  --db data/gpters.sqlite3 \
  --source-url https://www.gpters.org/ai-study-post \
  --cohort 22기 \
  --full
```

The scheduler entry point is `scripts/incremental_sync.sh`. It prints nothing when there are no changes, so scheduled checks do not generate messages or database writes.

## Serve the dashboard
```bash
./.venv/bin/python -m gpters_dashboard serve --db data/gpters.sqlite3
```

## Notes
- The exact gpters source URL is user-configurable.
- Keep `maxPages` low for site experiments until the HTML shape is understood.
- The crawler stores sync runs separately so you can tell a bad crawl from a bad UI.
- Search/filter queries are now handled server-side, so the browser remains a thin client.
