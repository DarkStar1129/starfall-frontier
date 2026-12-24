#!/usr/bin/env bash
# Local checks before committing: lint, the unit tests, and the headless smoke test.
#
#   bash check.sh                 run everything
#   bash check.sh -k palette      pass options to the unit tests (here: only tests matching "palette")
#   bash check.sh --setup         install the checking tools (pyflakes) into .venv
#   bash check.sh --install-hook  run these checks automatically before every git push
#
# Everything runs headless (SDL dummy video and audio) against a temporary save
# folder, so your real saves and settings are never read or written.
set -uo pipefail
GAME_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd -- "$GAME_DIR"
PYTHON="${STARFALL_PYTHON:-$GAME_DIR/.venv/bin/python}"

usage() { sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'; }

case "${1:-}" in
    -h|--help) usage; exit 0 ;;
    --setup)
        "$PYTHON" -m pip install -r requirements-dev.txt; exit $? ;;
    --install-hook)
        hooks="$(git rev-parse --git-path hooks 2>/dev/null)" || { echo "Not a git checkout." >&2; exit 1; }
        mkdir -p "$hooks"
        printf '%s\n' '#!/usr/bin/env bash' '# Installed by check.sh: run the local checks before pushing.' \
            'exec bash "$(git rev-parse --show-toplevel)/check.sh"' > "$hooks/pre-push"
        chmod +x "$hooks/pre-push"
        echo "Installed $hooks/pre-push. Skip it once with: git push --no-verify"
        exit 0 ;;
esac

if ! "$PYTHON" -c 'import pygame' >/dev/null 2>&1; then
    echo "No game environment at $PYTHON. Run bash setup_linux.sh first (or set STARFALL_PYTHON)." >&2
    exit 1
fi
if ! "$PYTHON" -m pyflakes --version >/dev/null 2>&1; then
    echo "pyflakes is not installed. Run: bash check.sh --setup" >&2
    exit 1
fi

SCRATCH="$(mktemp -d "${TMPDIR:-/tmp}/starfall-check-XXXXXX")"
trap 'rm -rf -- "$SCRATCH"' EXIT
export SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy PYGAME_HIDE_SUPPORT_PROMPT=1
export STARFALL_SAVE_DIR="$SCRATCH/saves"

if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    mapfile -t SOURCES < <(git ls-files --cached --others --exclude-standard '*.py')
else
    mapfile -t SOURCES < <(find . -name '*.py' -not -path './.venv/*' | sort)
fi

declare -a RESULTS=()
FAILED=0

step() {
    local name="$1"; shift
    local log="$SCRATCH/${name// /_}.log" start=$SECONDS
    printf '%-12s ' "$name"
    if "$@" >"$log" 2>&1; then
        echo "ok ($((SECONDS - start)) s)"
        RESULTS+=("ok    $name")
    else
        echo "FAILED ($((SECONDS - start)) s)"
        grep -v '^ALSA lib' "$log" | tail -n 40 | sed 's/^/    /'
        RESULTS+=("FAIL  $name")
        FAILED=1
    fi
}

run_tests() {  # every module in a process of its own, up to four at a time; with options, one plain run
    if (( $# )); then "$PYTHON" -m unittest discover -s tests "$@"; return; fi
    local jobs; jobs="$(nproc 2>/dev/null || echo 2)"; (( jobs > 4 )) && jobs=4
    ls -S tests/test_*.py | sed 's|.*/||; s|\.py$||' | PYTHONPATH="tests:." xargs -P "$jobs" -I{} sh -c '
        STARFALL_SAVE_DIR="$1/saves-$3" "$2" -m unittest "$3" >"$1/$3.log" 2>&1 || echo "$3" >>"$1/failed"' _ "$SCRATCH" "$PYTHON" {}
    echo "Ran $(cat "$SCRATCH"/test_*.log | awk '/^Ran /{n+=$2} END{print n+0}') tests in $(ls tests/test_*.py | wc -l) modules"
    if [[ -f "$SCRATCH/failed" ]]; then
        while read -r module; do echo "== $module"; tail -n 25 "$SCRATCH/$module.log" | sed "s|^|  |"; done <"$SCRATCH/failed"
        echo "FAILED"; return 1
    fi
    echo "OK"
}

summary_of() {  # the unittest result line, e.g. "Ran 442 tests ... OK"
    grep -E '^(Ran [0-9]+ tests?|OK|FAILED)' "$SCRATCH/$1.log" | tr '\n' ' '
}

step "compile" "$PYTHON" -m py_compile "${SOURCES[@]}"
step "lint" "$PYTHON" -m pyflakes "${SOURCES[@]}"
step "tests" run_tests "$@"
[[ -f "$SCRATCH/tests.log" ]] && echo "             $(summary_of tests)"
step "smoke test" "$PYTHON" main.py --smoke-test

echo
if (( FAILED )); then
    echo "Checks failed:"; printf '  %s\n' "${RESULTS[@]}"
    exit 1
fi
echo "All checks passed."
