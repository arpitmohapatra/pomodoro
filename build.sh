#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

APP_NAME="Pomodoro"
APP_BUNDLE="dist/${APP_NAME}.app"

echo "Stopping any running ${APP_NAME} app..."
osascript -e "tell application \"${APP_NAME}\" to quit" >/dev/null 2>&1 || true
pkill -x "${APP_NAME}" >/dev/null 2>&1 || true
sleep 1

echo "Removing previous build artifacts..."
rm -rf build dist

echo "Building ${APP_BUNDLE}..."
if command -v pyinstaller >/dev/null 2>&1; then
  pyinstaller Pomodoro.spec
else
  python3 -m PyInstaller Pomodoro.spec
fi

echo "Built ${APP_BUNDLE}"
