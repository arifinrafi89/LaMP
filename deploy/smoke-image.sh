#!/usr/bin/env bash
# Start the Render image (deploy/api.Dockerfile) as production does, and check it (A1.4).
#   deploy/smoke-image.sh <image> <DATABASE_URL>     (the database must be empty or LaMP's)
# It passes when /health answers, /ready reaches 200 (database, migrations at head, the job
# loop), the judges' demo sign-in works and its Today shows the proposal's short day, a number off the allow-list can't sign in, the demo
# controls are off, and no secret it was given shows up in the logs.
# CI's server.yml runs it on every PR; DOCKER=podman runs it locally.
set -euo pipefail
image=$1 db=$2 docker=${DOCKER:-docker} port=${PORT:-8765} name=lamp-smoke-$$
secret() { python3 -c "import secrets; print(secrets.token_urlsafe(48))"; }
declare -A S=([JWT_SECRET]=$(secret) [PHONE_PEPPER]=$(secret) [PII_KEY]=$(secret) [REGISTRY_KEY]=$(secret)
              [JOBS_TICK_SECRET]=$(secret) [APPLINK_CALLBACK_SECRET]=$(secret) [DEMO_CODE]=smoke-$RANDOM)
envs=(-e APP_ENV=production -e DEV_MODE=false -e "DATABASE_URL=$db" -e PROXY_HOPS=1 -e PORT=$port
      -e DEMO_ENABLED=true -e DEMO_RESET_WITH_CAPTURES=true -e LLM_MODE=replay -e APPLINK_MODE=mock
      -e APPLINK_ALLOWED_NUMBERS=01999990020,01999990030,01999990031)
for k in "${!S[@]}"; do envs+=(-e "$k=${S[$k]}"); done
cleanup() { $docker rm -f "$name" >/dev/null 2>&1 || true; }
trap cleanup EXIT
$docker run -d --name "$name" --network host "${envs[@]}" "$image" >/dev/null
base=http://127.0.0.1:$port/api/v1
fail() { echo "FAIL: $*"; $docker logs "$name" 2>&1 | tail -60; exit 1; }
for i in $(seq 1 60); do curl -sf "$base/health" >/dev/null && break; sleep 2; [ "$i" = 60 ] && fail "no /health in 2 minutes"; done
echo "ok: /health"
for i in $(seq 1 45); do code=$(curl -s -o /tmp/ready.json -w '%{http_code}' "$base/ready"); [ "$code" = 200 ] && break; sleep 2
  [ "$i" = 45 ] && fail "/ready is $code: $(cat /tmp/ready.json)"; done
echo "ok: /ready $(cat /tmp/ready.json)"
code=$(curl -s -o /tmp/demo.json -w '%{http_code}' -X POST "$base/auth/demo" -H 'content-type: application/json' \
       -H 'X-App-Version: 0.1.0' -d "{\"demo_code\": \"${S[DEMO_CODE]}\"}")
[ "$code" = 200 ] || fail "the demo sign-in is $code: $(cat /tmp/demo.json)"
grep -q access_token /tmp/demo.json || fail "the demo sign-in gave no token"
echo "ok: the demo sign-in"
token=$(python3 -c "import json; print(json.load(open('/tmp/demo.json'))['access_token'])")
curl -sf -o /tmp/today.json "$base/pharmacies/green-life/today" -H "Authorization: Bearer $token"      -H 'X-App-Version: 0.1.0' || fail "the demo's Today didn't answer"
python3 -c "import json, sys; p = json.load(open('/tmp/today.json'))['next_problem']; sys.exit(0 if (p['date'], p['amount']) == ('2026-10-26', 19000) else 1)"   || fail "the demo's Today isn't the proposal's 'Short BDT 19,000 on 26 Oct': $(cat /tmp/today.json)"
echo "ok: the demo shows the proposal's figures"
code=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$base/auth/otp/request" -H 'content-type: application/json' \
       -H 'X-App-Version: 0.1.0' -d '{"phone": "01912345678", "language": "en"}')
[ "$code" = 403 ] || fail "a number off APPLINK_ALLOWED_NUMBERS got $code at sign-in, not 403 (the mock's code is 123456)"
echo "ok: a stranger's number can't sign in"
code=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$base/dev/reset")
[ "$code" = 404 ] || [ "$code" = 405 ] || fail "/dev/reset answers $code in production"
echo "ok: no demo controls in production"
logs=$($docker logs "$name" 2>&1)
for k in "${!S[@]}"; do grep -qF -- "${S[$k]}" <<<"$logs" && fail "the logs hold $k"; done
echo "ok: no secret in the logs"
