#!/bin/bash
# Mac and Linux: installs what's needed the first time, then starts the app.
cd "$(dirname "$0")" || exit 1
if ! command -v python3 >/dev/null; then
  echo "Python 3 is needed. Install it from https://www.python.org/downloads/ and run this again."
  exit 1
fi
[ -x .venv/bin/python ] || python3 -m venv .venv || exit 1
echo "Checking for required packages..."
.venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt || exit 1
exec .venv/bin/python app.py
