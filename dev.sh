#!/usr/bin/env bash
# Start the app for local development: the backend on http://localhost:8000
# and the frontend on http://localhost:5173. Ctrl+C stops both.
#
#   ./dev.sh          start both
#   ./dev.sh --host   also let a phone on the same Wi-Fi open the frontend
#
# Sets things up when needed: creates backend/.venv, reinstalls the backend
# when pyproject.toml changes, runs npm ci when package-lock.json changes,
# then migrates and seeds the database every time (both are safe to repeat).
set -euo pipefail

cd "$(dirname "$0")"
root=$PWD

say() { printf '\n==> %s\n' "$*"; }
die() { printf 'dev.sh: %s\n' "$*" >&2; exit 1; }

port_in_use() { (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null; }

for port in 8000 5173; do
  if port_in_use "$port"; then
    die "port $port is already in use. Stop whatever is using it (is the app already running?) and try again."
  fi
done

# --- backend ---------------------------------------------------------------

cd "$root/backend"

if [[ ! -x .venv/bin/python ]]; then
  python=""
  for candidate in python3.12 python3.13 python3.14 python3; do
    if command -v "$candidate" >/dev/null &&
       "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 12))' 2>/dev/null; then
      python=$candidate
      break
    fi
  done
  [[ -n $python ]] || die "the backend needs Python 3.12 or newer, and none was found."
  say "Creating backend/.venv with $python"
  "$python" -m venv .venv
fi

if [[ ! -f .venv/.installed || pyproject.toml -nt .venv/.installed ]]; then
  say "Installing the backend"
  .venv/bin/pip install --quiet -e ".[dev]"
  touch .venv/.installed
fi

say "Migrating and seeding the database"
.venv/bin/alembic upgrade head
.venv/bin/python -m app.seed

# --- frontend --------------------------------------------------------------

cd "$root/frontend"

if [[ ! -f node_modules/.package-lock.json || package-lock.json -nt node_modules/.package-lock.json ]]; then
  say "Installing the frontend (npm ci)"
  npm ci
fi

# --- start both ------------------------------------------------------------

backend_pid=""
frontend_pid=""

stop() {  # stop <exit status>
  trap - INT TERM EXIT
  say "Stopping"
  for pid in $frontend_pid $backend_pid; do
    kill "$pid" 2>/dev/null || true
  done
  wait 2>/dev/null || true
  exit "$1"
}
trap 'stop 130' INT
trap 'stop 143' TERM
trap 'stop $?' EXIT

say "Starting the backend on http://localhost:8000"
(cd "$root/backend" && exec .venv/bin/uvicorn app.main:app --port 8000) &
backend_pid=$!

say "Starting the frontend on http://localhost:5173 (Ctrl+C stops both)"
(cd "$root/frontend" && exec node_modules/.bin/vite "$@") &
frontend_pid=$!

# Run until Ctrl+C, or until either server stops on its own.
while kill -0 "$backend_pid" 2>/dev/null && kill -0 "$frontend_pid" 2>/dev/null; do
  sleep 1
done
die "a server stopped unexpectedly, so both were stopped. The reason is in the output above."
