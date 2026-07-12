"""Add the src/ directory to sys.path when running from a checkout.

This keeps `python -m gpters_dashboard ...` working without requiring an
editable install while preserving the src layout for packaging.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / 'src'
if SRC.exists():
    sys.path.insert(0, str(SRC))
