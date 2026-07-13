#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PYTHON="$ROOT/.venv/bin/python"

OUTPUT="$($PYTHON -m gpters_dashboard sync \
  --db "$ROOT/data/gpters.sqlite3" \
  --source-url "https://www.gpters.org/ai-study-post" \
  --cohort "22기" \
  --max-pages 5)"

printf '%s' "$OUTPUT" | "$PYTHON" -c '
import json
import re
import sys

data = json.load(sys.stdin)
saved = int(data.get("saved_count") or 0)
updated = int(data.get("updated_count") or 0)
if saved or updated:
    message = data.get("message") or ""
    match = re.search(r"pages_checked=(\d+)", message)
    pages = match.group(1) if match else "?"
    print(f"GPTers 22기 자동 동기화 완료: 새 글 {saved}개, 변경 {updated}개 (확인 페이지 {pages})")
'
