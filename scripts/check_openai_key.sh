#!/usr/bin/env bash
#
# Confirm the OpenAI key actually works against the API.
#
# Two ways to supply the key:
#   1) Paste it into KEY="..." below, OR
#   2) Leave KEY="" and it will read backend/.env (the same value the app uses).
#
# ⚠️  If you paste a key below, DO NOT commit this file with the key in it.
#
set -euo pipefail

KEY=""   # <-- optionally paste your key here, e.g. KEY="sk-proj-..."

MODEL="${MODEL:-gpt-4o-mini}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Fall back to backend/.env if no key was pasted above.
if [ -z "$KEY" ]; then
  ENV_FILE="$SCRIPT_DIR/../.env"
  if [ -f "$ENV_FILE" ]; then
    KEY="$(grep -E '^KEY=' "$ENV_FILE" | head -1 | cut -d= -f2- \
           | sed -e 's/^"//' -e 's/"$//' -e "s/^'//" -e "s/'$//" -e 's/[[:space:]]*$//' -e 's/\r$//')"
    echo "Loaded KEY from $ENV_FILE"
  fi
fi

if [ -z "$KEY" ]; then
  echo "ERROR: no key found (paste one above or set KEY= in backend/.env)"; exit 1
fi

# Fingerprint without leaking the secret — catches truncation / stray whitespace.
echo "Key length: ${#KEY}  prefix: ${KEY:0:8}…  suffix: …${KEY: -4}"
echo

echo "== 1) Auth check  (GET /v1/models) =="
code=$(curl -sS -o /tmp/oai_check.json -w '%{http_code}' \
  https://api.openai.com/v1/models -H "Authorization: Bearer $KEY")
echo "HTTP $code"
if [ "$code" != "200" ]; then
  echo "AUTH FAILED — response:"; cat /tmp/oai_check.json; echo; exit 1
fi
echo "Auth OK ✅"
echo

echo "== 2) Chat completion  (model: $MODEL) =="
curl -sS https://api.openai.com/v1/chat/completions \
  -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" \
  -d "{\"model\":\"$MODEL\",\"messages\":[{\"role\":\"user\",\"content\":\"reply with the single word: pong\"}],\"max_tokens\":5}" \
  -w '\nHTTP %{http_code}\n'
