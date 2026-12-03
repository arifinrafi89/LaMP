#!/usr/bin/env bash
# Install and run LaMP's app on an Android phone that adb can see (USB, or wireless debugging),
# talking to the server from start-server.sh. Linux and macOS. Windows: run-on-phone.ps1.
#
#   scripts/phone-test/run-on-phone.sh                    the only phone connected
#   scripts/phone-test/run-on-phone.sh 192.168.1.5:41234  pick one (an id from `adb devices`)
#
# `adb reverse` makes the phone's 127.0.0.1:8000 reach this computer's 127.0.0.1:8000 over the
# adb connection, so the server is never open to the Wi-Fi and no firewall rule is needed.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
PORT=${PORT:-8000}

ADB=""
for c in "${ANDROID_HOME:-}/platform-tools/adb" "${ANDROID_SDK_ROOT:-}/platform-tools/adb" \
         "$HOME/Android/Sdk/platform-tools/adb" "$HOME/Library/Android/sdk/platform-tools/adb"; do
  [ -x "$c" ] && { ADB=$c; break; }
done
[ -n "$ADB" ] || ADB=$(command -v adb || true)
[ -n "$ADB" ] || { echo "adb not found: install Android Studio, or set ANDROID_HOME to the Android SDK"; exit 1; }
command -v flutter >/dev/null || { echo "flutter not found: install Flutter 3.50.1 and put its bin/ on PATH"; exit 1; }

"$ADB" start-server >/dev/null 2>&1 || true
DEVICES=$("$ADB" devices | awk 'NR > 1 && $2 == "device" {print $1}')
if [ -n "${1:-}" ]; then
  DEVICE=$1
  echo "$DEVICES" | grep -qx "$DEVICE" || { echo "$DEVICE isn't connected. adb sees:"; "$ADB" devices; exit 1; }
else
  COUNT=$(echo "$DEVICES" | grep -c . || true)
  if [ "$COUNT" = 0 ]; then
    echo "No phone connected. See docs/ANDROID_TESTING.md, step 3, then check with: $ADB devices"
    "$ADB" devices; exit 1
  elif [ "$COUNT" != 1 ]; then
    echo "More than one phone: run it again with one of these ids:"; echo "$DEVICES"; exit 1
  fi
  DEVICE=$DEVICES
fi

curl -sf "http://127.0.0.1:$PORT/api/v1/health" >/dev/null || {
  echo "The server isn't running on port $PORT: start scripts/phone-test/start-server.sh in another terminal first."; exit 1; }

"$ADB" -s "$DEVICE" reverse "tcp:$PORT" "tcp:$PORT" >/dev/null
echo "== Phone $DEVICE: its 127.0.0.1:$PORT now reaches this computer's server"
cd "$ROOT/mobile"
flutter pub get >/dev/null
exec flutter run -d "$DEVICE" --dart-define="LAMP_API_URL=http://127.0.0.1:$PORT/api/v1"
