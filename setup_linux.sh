#!/usr/bin/env bash
# Run with: bash setup_linux.sh (also works from fish without activating a venv).
set -euo pipefail
GAME_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd -- "$GAME_DIR"
PYTHON_BIN="${STARFALL_PYTHON:-python3}"
if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
    echo "Python 3 is missing. See README.md for your distribution's install command." >&2
    exit 1
fi
"$PYTHON_BIN" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else "Python 3.10 or newer is required.")'
if [[ ! -d .venv ]]; then
    if ! "$PYTHON_BIN" -m venv .venv; then
        echo "Could not create .venv. Ubuntu/Debian need python3-venv. See README.md." >&2
        exit 1
    fi
fi
if ! .venv/bin/python -c 'import sys; assert sys.version_info >= (3, 10)' 2>/dev/null; then
    echo "The existing .venv is incomplete or incompatible. Rename it, then rerun this script." >&2
    exit 1
fi
if ! .venv/bin/python -m pip --version >/dev/null 2>&1; then
    .venv/bin/python -m ensurepip --upgrade
fi
# pygame and pygame-ce provide the same import name; avoid a mixed installation.
if .venv/bin/python -m pip show pygame >/dev/null 2>&1; then
    .venv/bin/python -m pip uninstall -y pygame
    .venv/bin/python -m pip install --force-reinstall --only-binary=:all: -r requirements.txt
else
    .venv/bin/python -m pip install --only-binary=:all: -r requirements.txt
fi
.venv/bin/python -c 'import pygame; print("Ready: pygame-ce", pygame.version.ver)'
echo "Setup complete. Start the game with: bash run_linux.sh"
