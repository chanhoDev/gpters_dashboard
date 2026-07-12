# tests/ module guide

## Purpose
- Keep parser, storage, and sync behavior pinned with fixture-backed tests.
- Prefer small, behavior-level tests over implementation detail assertions.

## Quick commands
```bash
python3 -m unittest discover -s tests -p 'test_*.py'
python3 -m unittest tests.test_parser.ParserTest.test_extract_posts_from_list_page -v
```

## Important files
- `tests/test_parser.py`
- `tests/test_storage.py`
- `tests/test_service.py`
- `tests/fixtures/*.html`

## Test rules
- Add or update HTML fixtures before changing parser expectations.
- For sync behavior, use `StaticFetcher` so tests stay deterministic.
- Keep tests runnable with the standard library: `python -m unittest discover -s tests -p 'test_*.py'`.

## Gotchas
- Query parameters with Korean text must be URL-encoded in ad-hoc smoke tests.
- The repository uses SQLite files created on the fly inside `tempfile.TemporaryDirectory()`.
- **Why:** a fixture failure is the earliest reliable warning that the source site changed.
