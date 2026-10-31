#!/usr/bin/env bash
# Claude adapter: report shared memory files; never stage or modify repository files.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd)"
echo "[post-session] Shared memory report"

if command -v python >/dev/null 2>&1; then
    python - "$PROJECT_ROOT" <<'PY'
from datetime import datetime
from pathlib import Path
import sys

root = Path(sys.argv[1])
today = datetime.now().date()
for path in sorted((root / ".agents" / "agents").glob("*/memory/*.md")):
    if datetime.fromtimestamp(path.stat().st_mtime).date() == today:
        print("[post-session] Today-modified:", path.relative_to(root).as_posix())
print("[post-session] Done; shared memory remains unstaged")
PY
else
    echo "[post-session] Python unavailable; review .agents/agents/*/memory/ manually"
fi
