#!/usr/bin/env bash
set -euo pipefail
GAME_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd -- "$GAME_DIR"
export PYGAME_HIDE_SUPPORT_PROMPT=1
if ! "$GAME_DIR/.venv/bin/python" -c 'import pygame' >/dev/null 2>&1; then
    echo "Run bash setup_linux.sh first. If Python was upgraded, see README.md." >&2
    exit 1
fi
exec "$GAME_DIR/.venv/bin/python" "$GAME_DIR/main.py" "$@"
