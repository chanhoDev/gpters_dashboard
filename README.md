# gpters 22기 사례글 대시보드

gpters 사이트의 22기 사례글을 수집해서 한 화면에서 검색/필터/조회할 수 있는 **별도 Git 저장소**입니다.

## What this repo is
- crawler: gpters 목록/상세 페이지를 읽어 SQLite에 저장
- dashboard: 브라우저에서 목록, 상세, 최근 동기화 기록을 확인
- evals: fixture 기반 스모크 체크와 반복 가능한 검증

## Project layout
- `src/gpters_dashboard/` — parser, storage, sync service, HTTP server
- `web/` — dashboard UI (`index.html`, `app.js`, `styles.css`)
- `tests/` — unittest suite and HTML fixtures
- `docs/` — architecture, operations, verification, ADRs
- `scripts/` — repo hygiene scripts
- `evals/` — smoke scenarios and expected output
- `agent-metrics/` — optional usage/telemetry notes

## Quick commands
```bash
python3 scripts/check_context_paths.py
python3 -m unittest discover -s tests -p 'test_*.py'
./.venv/bin/python -m gpters_dashboard init-db --db data/gpters.sqlite3
./.venv/bin/python -m gpters_dashboard serve --db data/gpters.sqlite3
```

## How to run locally
1. Create the editable environment once:
   ```bash
   uv venv .venv
   uv pip install -e . --python .venv/bin/python
   ```
2. Initialize the database:
   ```bash
   ./.venv/bin/python -m gpters_dashboard init-db --db data/gpters.sqlite3
   ```
3. Start the dashboard:
   ```bash
   ./.venv/bin/python -m gpters_dashboard serve --db data/gpters.sqlite3
   ```
4. Open `http://127.0.0.1:8000`.

## Source URL note
The exact gpters source URL is intentionally **configurable**. Use the `Source URL` field in the UI or `--source-url` on the CLI.

## Non-obvious rules
- Keep parser expectations in `tests/fixtures/` first.
- Use `dataclasses.asdict()` when serializing `slots=True` models.
- `sitecustomize.py` makes the src layout runnable from checkout.
- JSON API responses are camelCase for the browser; Python models remain snake_case internally.

## Related docs
- [Architecture](docs/ARCHITECTURE.md)
- [Operations](docs/OPERATIONS.md)
- [Verification](docs/VERIFICATION.md)
- [Decisions](docs/DECISIONS.md)
- [Agent navigation](CLAUDE.md)
