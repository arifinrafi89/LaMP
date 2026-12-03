#!/usr/bin/env bash
# LaMP's server on this computer, for testing the app on an Android phone (docs/ANDROID_TESTING.md).
# Linux and macOS. Windows: start-server.ps1.
#
#   scripts/phone-test/start-server.sh            start it (keeps the test data from last time)
#   scripts/phone-test/start-server.sh --fresh    start with an empty database
#
# Test mode only: the Applink mock (every code is 123456, nothing is sent or charged), recorded
# AI answers (no OpenAI calls), and a throwaway SQLite database in .phone-test/. It listens on
# 127.0.0.1 only; the phone reaches it through `adb reverse` (run-on-phone.sh), not the Wi-Fi.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
WORK="$ROOT/.phone-test"
PORT=${PORT:-8000}
mkdir -p "$WORK"

PY=""
for c in python3.14 python3.13 python3.12 python3 python; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 12))' 2>/dev/null; then
    PY=$c; break
  fi
done
[ -n "$PY" ] || { echo "Python 3.12 or later is needed: https://www.python.org/downloads/"; exit 1; }

if [ ! -x "$WORK/venv/bin/python" ]; then
  echo "== First run: setting up Python packages in .phone-test/venv (a few minutes)"
  "$PY" -m venv "$WORK/venv"
fi
"$WORK/venv/bin/python" -m pip install -q --disable-pip-version-check -e "$ROOT/backend"

if [ "${1:-}" = "--fresh" ]; then rm -f "$WORK/lamp.db"; echo "== Starting with an empty database"; fi

export DATABASE_URL="sqlite:///$WORK/lamp.db" DEV_MODE=true APPLINK_MODE=mock LLM_MODE=replay
export DEMO_ENABLED=true DEMO_CODE=${DEMO_CODE:-lamp-demo}
cd "$ROOT/backend"
if ! out=$("$WORK/venv/bin/python" -m alembic upgrade heads 2>&1); then
  echo "$out"; echo "The database migration failed: run it again with --fresh"; exit 1
fi
echo "== LaMP server on http://127.0.0.1:$PORT (Ctrl+C stops it)"
echo "   Sign-in code for any number: 123456 · demo shop code: $DEMO_CODE"
exec "$WORK/venv/bin/python" -m uvicorn app.main:app --host 127.0.0.1 --port "$PORT"
