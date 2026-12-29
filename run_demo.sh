#!/usr/bin/env sh
# Set up (first run only) and start StillKnows in demo mode.
#   sh run_demo.sh [port]
set -eu
cd "$(dirname "$0")"
PORT="${1:-8000}"

find_python() {
    if [ -x .venv/bin/python ]; then PY=.venv/bin/python
    elif [ -x .venv/Scripts/python.exe ]; then PY=.venv/Scripts/python.exe
    else PY=""
    fi
}

find_python
if [ -z "$PY" ]; then
    echo "Creating .venv ..."
    if command -v python3 >/dev/null 2>&1; then python3 -m venv .venv; else python -m venv .venv; fi
    find_python
fi
"$PY" -c 'import sys; sys.exit(sys.version_info < (3, 11))' || {
    echo "Python 3.11 or newer is needed. Delete .venv and try again." >&2; exit 1; }

"$PY" -m pip install --quiet --disable-pip-version-check -r requirements.txt

echo "StillKnows (demo mode): http://127.0.0.1:$PORT/  (Ctrl+C to stop)"
STILLKNOWS_DEMO=1 exec "$PY" -m stillknows.server --port "$PORT"
