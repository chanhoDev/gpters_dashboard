# scripts/ module guide

## Purpose
- Keep repo hygiene checks and context validation scripts here.

## Quick commands
```bash
python3 scripts/check_context_paths.py
```

## Files
- `scripts/check_context_paths.py` — verifies required navigation/context docs

## Rules
- Scripts must run with plain `python3` and no extra dependencies.
- If you add more scripts, document the expected command in `README.md` and `docs/OPERATIONS.md`.
- **Why:** the CI and hooks depend on this script staying dependency-free.
