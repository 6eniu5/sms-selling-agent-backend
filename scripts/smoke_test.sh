#!/usr/bin/env bash
#
# End-to-end smoke test: drives the same endpoints the UI uses and asserts the
# agent behaves correctly. Requires the backend running (./scripts/run_local.sh).
#
#   ./scripts/smoke_test.sh                 # tests http://localhost:8000
#   BASE=http://localhost:8000 ./scripts/smoke_test.sh
#
# Exits 0 if all checks pass, non-zero otherwise.
#
set -euo pipefail

BASE="${BASE:-http://localhost:8000}"
RUN="$$"                       # unique buyer suffix so reruns aren't deduped
A="alice_$RUN"
B="bob_$RUN"

echo "Smoke test against $BASE  (buyers: $A, $B)"

# 0) Backend reachable?
if ! curl -sf "$BASE/health" >/dev/null 2>&1; then
  echo "ERROR: backend not reachable at $BASE"
  echo "Start it first:  cd backend && ./scripts/run_local.sh"
  exit 1
fi

# 1) Resolve the seeded listing id
LISTING="$(curl -s "$BASE/api/listings?limit=1" \
  | python3 -c "import sys,json;print(json.load(sys.stdin)['items'][0]['id'])")"
echo "Using listing #$LISTING"

post() {
  curl -s -X POST "$BASE/api/sms/inbound" \
    -H 'Content-Type: application/json' -d "$1" >/dev/null
}

# 2) Send the scenario: an inquiry, a below-min offer, an at/above-min offer
post "{\"buyer_username\":\"$A\",\"text\":\"is this still available?\",\"listing_id\":$LISTING}"
post "{\"buyer_username\":\"$A\",\"text\":\"I can do \$450\",\"listing_id\":$LISTING}"
post "{\"buyer_username\":\"$B\",\"text\":\"I will pay \$700\",\"listing_id\":$LISTING}"

# 3) Poll for async processing, then assert
BASE="$BASE" LISTING="$LISTING" A="$A" B="$B" python3 <<'PY'
import json, os, sys, time
from urllib.parse import quote
from urllib.request import urlopen

base, listing = os.environ["BASE"], os.environ["LISTING"]
A, B = os.environ["A"], os.environ["B"]

def get(path):
    with urlopen(base + path) as r:
        return json.load(r)

def buyer_offers():
    items = get(f"/api/listings/{listing}/offers")["items"]
    return {o["buyer_username"]: o for o in items if o["buyer_username"] in (A, B)}

def buyer_messages(name):
    convos = get(f"/api/convos?listing_id={listing}&buyer_username={quote(name)}")["items"]
    if not convos:
        return []
    return get(f"/api/convos/{convos[0]['id']}/messages")["items"]

# Wait up to ~20s for the worker to drain.
deadline = time.time() + 20
offers, msgs_a = {}, []
while time.time() < deadline:
    offers = buyer_offers()
    msgs_a = buyer_messages(A)
    if A in offers and B in offers and any(m["sender"] == "agent" for m in msgs_a):
        break
    time.sleep(1)

print("\n--- alice thread ---")
for m in msgs_a:
    print(f"  [{m['sender']:5}] ({m['kind'] or '-'}) {m['content'][:64]}")
print("--- offers ---")
for name, o in offers.items():
    print(f"  {name}: ${o['amount']:.0f} -> {o['status']}")

checks = [
    ("alice's $450 offer is rejected (below min)",
     offers.get(A, {}).get("status") == "rejected" and offers.get(A, {}).get("amount") == 450),
    ("bob's $700 offer is pending (in the running)",
     offers.get(B, {}).get("status") == "pending" and offers.get(B, {}).get("amount") == 700),
    ("alice's inquiry got an agent reply",
     any(m["sender"] == "agent" for m in msgs_a)),
    ("each buyer has their own offer",
     A in offers and B in offers),
]

print("\n--- checks ---")
ok = True
for name, passed in checks:
    print(f"  [{'PASS' if passed else 'FAIL'}] {name}")
    ok = ok and passed

print("\nSMOKE TEST: " + ("PASSED ✅" if ok else "FAILED ❌"))
sys.exit(0 if ok else 1)
PY
