# docs/ module guide

## Purpose
- Capture architecture, operations, verification, and decision records.
- Treat this directory as the repository's agent-facing handbook.

## Quick commands
```bash
python3 -m unittest discover -s tests -p 'test_*.py'
```

## Key files
- `docs/ARCHITECTURE.md`
- `docs/OPERATIONS.md`
- `docs/VERIFICATION.md`
- `docs/DECISIONS.md`
- `docs/adr/*.md`

## Rules
- Prefer direct links to source files over paraphrase.
- Record non-obvious decisions as ADRs so future runs do not rediscover them.
- **Note:** architecture docs should explain change patterns, not merely list files.
