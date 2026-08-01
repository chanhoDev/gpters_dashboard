# GPTers 기수별 사례글 대시보드

GPTers 사이트의 22기·23기 사례글을 수집해서 기수별로 검색/필터/조회할 수 있는 **별도 Git 저장소**입니다.

## What this repo is
- crawler: gpters 목록/상세 페이지를 읽어 SQLite에 저장
- dashboard: 브라우저에서 목록, 상세, 최근 동기화 기록을 확인
- list view: 선택한 기수의 사례글을 카테고리별로 묶고 한줄 요약으로 보여줌
- evals: fixture 기반 스모크 체크와 반복 가능한 검증
- source tuning: `discover-source` 로 후보 URL을 빠르게 찾음
- incremental sync: 최신 페이지부터 확인하고 변경이 없는 페이지에서 즉시 중단
- background refresh: 15분 주기 스크립트가 새 글·변경 글이 있을 때만 DB를 갱신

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
./.venv/bin/python -m gpters_dashboard discover-source --base-url https://example.com --cohort 22기
./.venv/bin/python -m gpters_dashboard sync --db data/gpters.sqlite3 --source-url https://www.gpters.org/ai-study-post --cohort 22기
./.venv/bin/python -m gpters_dashboard sync --db data/gpters.sqlite3 --source-url https://www.gpters.org/ai-study-post --cohort 23기
./.venv/bin/python -m gpters_dashboard serve --db data/gpters.sqlite3
```

## How to run locally
1. Create the editable environment once:
   ```bash
   uv venv .venv
   uv pip install -e . --python .venv/bin/python
   ```
2. The confirmed gpters source for this project is:
   ```text
   https://www.gpters.org/ai-study-post
   ```
3. Initialize the database:
   ```bash
   ./.venv/bin/python -m gpters_dashboard init-db --db data/gpters.sqlite3
   ```
4. Start the dashboard:
   ```bash
   ./.venv/bin/python -m gpters_dashboard serve --db data/gpters.sqlite3
   ```
5. Open `http://127.0.0.1:8000`.

## Search / filter improvements
- Search now runs through the backend and ranks by relevance.
- Filters include tag, date range, sort order, and cohort.
- The UI highlights matched terms in the list and detail panel.

## Non-obvious rules
- Keep parser expectations in `tests/fixtures/` first.
- Use `dataclasses.asdict()` when serializing `slots=True` models.
- `sitecustomize.py` makes the src layout runnable from checkout.
- JSON API responses are camelCase for the browser; Python models remain snake_case internally.
- **Why:** search/filter changes should stay server-backed so the client does not become the source of truth.

## Related docs
- [Architecture](docs/ARCHITECTURE.md)
- [Operations](docs/OPERATIONS.md)
- [Verification](docs/VERIFICATION.md)
- [Decisions](docs/DECISIONS.md)
- [Agent navigation](CLAUDE.md)
