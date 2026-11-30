#!/bin/bash
# IG Research - double-click this file to start the app on a Mac.
cd "$(dirname "$0")" || exit 1

pause_exit() { echo; read -r -p "Press Enter to close this window." _; exit "${1:-0}"; }

PY="$(command -v python3 || true)"
if [ -z "$PY" ] || ! "$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
  echo
  echo " Python is not installed yet (or it is too old)."
  echo " 1. A web page will open. Click the big yellow \"Download Python\" button and run the installer."
  echo " 2. When it finishes, double-click this start file again."
  open "https://www.python.org/downloads/"
  pause_exit 1
fi

if [ ! -x .venv/bin/python ]; then
  echo
  echo " First-time setup. This takes a few minutes, only once."
  echo
  "$PY" -m venv .venv || { echo " Setup failed. Check your internet and try again."; pause_exit 1; }
fi

if ! cmp -s requirements.txt .venv/req.txt; then
  echo " Installing the parts the app needs..."
  .venv/bin/python -m pip install --disable-pip-version-check -q --upgrade pip
  .venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt \
    || { echo " Setup did not finish. Check your internet and double-click this file again."; pause_exit 1; }
  cp requirements.txt .venv/req.txt
fi

echo
echo " IG Research is starting. Your browser will open in a moment."
echo " Keep this window open while you use the app. Close it to stop the app."
echo
.venv/bin/python igr.py serve
pause_exit 0
