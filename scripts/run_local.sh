#!/usr/bin/env bash
#
# One-command local run for the backend — no Docker / Postgres / Redis needed.
# Creates a venv, installs deps, and serves the API on http://localhost:8000
# against a local SQLite file. The demo auction is seeded automatically.
#
#   cd backend && ./scripts/run_local.sh
#
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$BACKEND_DIR"

# 1) Pick a Python. psycopg2-binary has no wheels for 3.14 yet, so prefer 3.12/3.13.
PY=""
for c in python3.12 python3.13 python3.11 python3; do
  if command -v "$c" >/dev/null 2>&1; then PY="$c"; break; fi
done
[ -z "$PY" ] && { echo "ERROR: no python3 found"; exit 1; }
echo "Using $($PY --version)"

# 2) venv + dependencies
[ -d .venv ] || "$PY" -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
pip install -q --upgrade pip
pip install -q -r requirements.txt -r requirements-dev.txt

# 3) OpenAI key status (informational — the agent falls back to rules without it)
if [ -f .env ] && grep -q '^KEY=' .env; then
  echo "Found KEY in .env — verify it with: ./scripts/check_openai_key.sh"
else
  echo "No KEY in .env yet — the agent will use the deterministic fallback brain."
  echo "Add one as  KEY=\"sk-...\"  in backend/.env to enable the LLM."
fi

# 4) Run on local SQLite (auto-creates tables + seeds the demo listing)
export DATABASE_URL="sqlite:///$BACKEND_DIR/local.db"
export AUTO_CREATE_TABLES=true
echo
echo "API docs  -> http://localhost:8000/docs"
echo "Health    -> http://localhost:8000/health"
echo
exec uvicorn app.main:app --reload --port 8000
