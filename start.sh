#!/usr/bin/env bash
# Local launcher (Git Bash / Linux / macOS). No Docker. Run from anywhere: ./start.sh
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$SCRIPT_DIR/backend"
FRONTEND_DIR="$SCRIPT_DIR/frontend"
PIDS_FILE="$SCRIPT_DIR/.pids"
PORTS_FILE="$SCRIPT_DIR/.ports"
LOG_DIR="$SCRIPT_DIR/.logs"

echo "== Prerequisites"
PYTHON=""
for c in python3 python; do
  if "$c" -c 'import sys' >/dev/null 2>&1; then PYTHON=$c; break; fi
done
if [ -z "$PYTHON" ]; then echo "Python 3.11+ is required but was not found." >&2; exit 1; fi
if ! "$PYTHON" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)'; then
  echo "Python 3.11+ is required (found $("$PYTHON" --version 2>&1))." >&2; exit 1
fi
if ! command -v node >/dev/null 2>&1 || ! command -v npm >/dev/null 2>&1; then
  echo "Node.js and npm are required (see engines.node in frontend/package.json)." >&2; exit 1
fi
# engines.node is ">=20.19"; read the minimum from package.json so the two cannot drift.
NODE_MIN="$(node -p "(require('$(cygpath -m "$FRONTEND_DIR" 2>/dev/null || echo "$FRONTEND_DIR")/package.json').engines.node.match(/[0-9]+\.[0-9]+/)||['20.19'])[0]")"
if ! node -e "const [a,b]='$NODE_MIN'.split('.').map(Number);const [x,y]=process.versions.node.split('.').map(Number);process.exit(x>a||(x===a&&y>=b)?0:1)"; then
  echo "Node.js >= $NODE_MIN is required (found $(node -v))." >&2; exit 1
fi

echo "== Stopping previous run"
if [ -f "$PIDS_FILE" ]; then
  while read -r pid; do
    [ -n "$pid" ] && { pkill -P "$pid" 2>/dev/null || true; kill "$pid" 2>/dev/null || true; }
  done < "$PIDS_FILE"
  rm -f "$PIDS_FILE"
fi
rm -f "$PORTS_FILE"
mkdir -p "$LOG_DIR"

echo "== Backend setup"
cd "$BACKEND_DIR"
if [ ! -d .venv ]; then "$PYTHON" -m venv .venv; fi
if [ -f .venv/Scripts/activate ]; then
  # shellcheck disable=SC1091
  . .venv/Scripts/activate
else
  # shellcheck disable=SC1091
  . .venv/bin/activate
fi
[ -f .env ] || cp dev.env .env
pip install --quiet .
alembic upgrade head
python -m app.seed

echo "== Frontend setup"
cd "$FRONTEND_DIR"
npm ci --no-audit --no-fund

echo "== Ports"
cd "$BACKEND_DIR"
free_port() {
  python - "$1" <<'PY'
import socket, sys
port = int(sys.argv[1])
while port < 65535:
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", port))
        s.close()
        print(port)
        break
    except OSError:
        s.close()
        port += 1
PY
}
BACKEND_PORT="$(free_port 9000)"
FRONTEND_PORT="$(free_port 5173)"
if [ "$FRONTEND_PORT" = "$BACKEND_PORT" ]; then FRONTEND_PORT="$(free_port $((FRONTEND_PORT + 1)))"; fi

# CORS must be in .env BEFORE the backend starts.
python - "$FRONTEND_PORT" <<'PY'
import re, sys
port = sys.argv[1]
origins = f"http://localhost:{port},http://127.0.0.1:{port}"
text = open(".env", encoding="utf-8").read()
line = f"CORS_ORIGINS={origins}"
if re.search(r"^CORS_ORIGINS=.*$", text, re.M):
    text = re.sub(r"^CORS_ORIGINS=.*$", line, text, flags=re.M)
else:
    text = text.rstrip("\n") + "\n" + line + "\n"
open(".env", "w", encoding="utf-8").write(text)
PY

echo "== Starting servers"
uvicorn app.main:app --host 127.0.0.1 --port "$BACKEND_PORT" > "$LOG_DIR/backend.log" 2>&1 &
BACKEND_PID=$!
cd "$FRONTEND_DIR"
BACKEND_PORT=$BACKEND_PORT npm run dev -- --port "$FRONTEND_PORT" --strictPort > "$LOG_DIR/frontend.log" 2>&1 &
FRONTEND_PID=$!
printf '%s\n%s\n' "$BACKEND_PID" "$FRONTEND_PID" > "$PIDS_FILE"
printf '%s\n%s\n' "$BACKEND_PORT" "$FRONTEND_PORT" > "$PORTS_FILE"

cd "$BACKEND_DIR"
CREDS="$(python - <<'PY'
from app.config import get_settings
from app.seed_data.personas import PERSONAS
password = get_settings().seed_default_password
print(f"Password for every account: {password}")
for p in PERSONAS:
    print(f"  {p.login_name:<15} {p.base_role}")
PY
)"

echo
echo "App:      http://localhost:$FRONTEND_PORT"
echo "API docs: http://localhost:$BACKEND_PORT/docs"
echo "API:      http://localhost:$BACKEND_PORT/api/v1  (same origin via http://localhost:$FRONTEND_PORT/api/v1)"
echo "Health:   http://localhost:$BACKEND_PORT/health  and  /health/ready"
echo
echo "Seed credentials (development only):"
echo "$CREDS"
echo
echo "Logs in $LOG_DIR. Stop with ./stop.sh"

wait
