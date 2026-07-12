from pathlib import Path

root = Path(__file__).resolve().parents[1]
required = [
    root / 'README.md',
    root / 'CLAUDE.md',
    root / 'AGENTS.md',
    root / 'docs' / 'ARCHITECTURE.md',
    root / 'docs' / 'OPERATIONS.md',
    root / 'docs' / 'VERIFICATION.md',
]

missing = [str(path.relative_to(root)) for path in required if not path.exists()]
if missing:
    print('Missing context files:')
    for item in missing:
        print('-', item)
    raise SystemExit(1)
print('All required context files exist.')
