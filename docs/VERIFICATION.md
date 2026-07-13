# Verification

## Required commands
```bash
python3 scripts/check_context_paths.py
python3 -m unittest discover -s tests -p 'test_*.py'
./.venv/bin/python -m gpters_dashboard init-db --db data/gpters.sqlite3
./.venv/bin/python -m gpters_dashboard discover-source --base-url https://example.com --cohort 22기
./.venv/bin/python -m gpters_dashboard serve --db data/gpters.sqlite3
```

## End-to-end smoke
1. Start a static server for `tests/fixtures/` or a copied fixture tree.
2. Call `POST /api/sync` with `sourceUrl` and `maxPages=1`.
3. Call `GET /api/posts?cohort=22기&query=...&tag=...` and confirm filtered records exist.
4. Re-run the same sync and confirm the record is updated, not duplicated.
5. Open the dashboard and confirm each category section shows a one-line summary and that clicking a card shows the full content.
6. Call `GET /api/posts/{id}/rich` and confirm sanitized HTML contains the source headings and images without scripts or event-handler attributes.
7. Confirm list rows show BetterMode reply counts, the rich endpoint returns source reply bodies, and `POST /api/posts/{id}/comments` persists a local dashboard comment.
8. Run the default sync twice and confirm the second run reports `mode=incremental`, `pages_checked=1`, and zero saved/updated records.
9. Run `scripts/incremental_sync.sh` with no remote changes and confirm stdout is empty.

## Actual tested source
- `https://www.gpters.org/ai-study-post`
- Verified sync result: 100 discovered, 100 saved on a clean database.

## Expected output
- Parser unit tests pass.
- Storage unit tests pass.
- Service unit tests pass.
- Dashboard health endpoint returns `{"ok": true}`.
- `discover-source` prints a resolved list URL when one of the candidates matches.

## Failure signals
- `ModuleNotFoundError`: use the repo checkout with `sitecustomize.py` or an editable install.
- `RemoteDisconnected`: inspect the API traceback and fix serialization or routing.
- Zero stored posts: confirm the source URL and cohort filter match the fixture.
- Search returning unexpected rows: check the normalized terms and tag/date filters in `storage.py`.
