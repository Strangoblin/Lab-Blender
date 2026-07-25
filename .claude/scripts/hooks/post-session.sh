#!/usr/bin/env bash
# Post-session hook: update MEMORY.md with recent session summary
# Triggered by settings.json hooks.onSessionEnd

set -euo pipefail
cd "c:/Programs/BlenderProjects/Lab-B"

echo "[post-session] $(date '+%Y-%m-%d %H:%M')"

# Check if MEMORY.md exists
if [ ! -f ".claude/MEMORY.md" ]; then
    echo "[post-session] MEMORY.md not found, skipping"
    exit 0
fi

# Update last_updated in any memory files modified this session
for f in .claude/memory/*.md; do
    if [ -f "$f" ] && [ "$(date -r "$f" '+%Y-%m-%d')" = "$(date '+%Y-%m-%d')" ]; then
        echo "[post-session] Today-modified: $(basename "$f")"
    fi
done

# Ensure git tracks any new memory files
git add .claude/memory/*.md .claude/MEMORY.md 2>/dev/null || true

echo "[post-session] Done"
