#!/bin/bash
# Mirx on the Mac: the pill with its buttons (scripts/mirx_app.py), the same one as on Windows. Mirx.app opens
# this file in Terminal, so the game runs with the permissions Terminal already has (Screen Recording and
# Accessibility) and macOS asks for nothing new. The pill is drawn by a Python that has Tk 8.6 or newer; the
# game itself runs on the project's own Python (.venv). If the pill cannot start, the plain box comes up instead.
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$root" || exit 1
venv="$root/.venv/bin/python"
mkdir -p runs/app
has_tk() { [ -x "$1" ] && "$1" -c "import tkinter, sys; sys.exit(0 if tkinter.TkVersion >= 8.6 else 1)" >/dev/null 2>&1; }
tkpy="${MIRX_APP_PYTHON:-$(cat runs/app/pill_python 2>/dev/null)}"
if ! has_tk "$tkpy"; then
  tkpy=""
  for c in "$venv" "$HOME"/.local/bin/python3.1[0-9] "$HOME"/.local/share/uv/python/*/bin/python3 \
           /Library/Frameworks/Python.framework/Versions/Current/bin/python3 /opt/homebrew/bin/python3 /usr/local/bin/python3; do
    if has_tk "$c"; then tkpy="$c"; break; fi
  done
fi
# One Mirx at a time: an earlier pill, bar or box is closed, unless it is in the middle of a set.
# (The patterns name exactly how Mirx itself is started, so nothing else that mentions these files is touched.)
kill_tree() { local c; for c in $(pgrep -P "$1" 2>/dev/null); do kill_tree "$c"; done; kill "$1" >/dev/null 2>&1; }
others="$( { pgrep -f '^/bin/bash [^ ]*scripts/mac/app_(pill|bar|dialog)\.command$'; pgrep -f '[Pp]ython[0-9.]* [^ ]*scripts/(mac/mirx_bar|mirx_app)\.py( |$)'; } 2>/dev/null | grep -vx "$$" | sort -u)"
if [ -n "$others" ] && pgrep -f "phone_subway_play.py" >/dev/null 2>&1; then
  echo "Mirx is already open and a set is running. Use that one."; exit 0
fi
for old in $others; do kill_tree "$old"; done
if [ -z "$tkpy" ]; then
  echo "No Python with Tk 8.6 or newer on this Mac, so the pill cannot be drawn. The buttons come up in a plain box."
  exec "$root/scripts/mac/app_dialog.command"
fi
echo "Mirx: the pill with the buttons is at the top of the screen (drawn by $tkpy). Closing this window ends Mirx."
echo "After Play Subway Surfers, take your hand off the mouse: the game starts when the mouse is still."
echo "The pill leaves the screen while a set is played, so nothing of Mirx lies over the phone, and comes back after it."
MIRX_PYTHON="$venv" "$tkpy" scripts/mirx_app.py --no-voice 2> >(tee runs/app/pill_error.log >&2)
code=$?
[ "$code" -eq 0 ] && exit 0
echo
echo "The Mirx pill did not start on this Mac (code $code; the reason is above and in runs/app/pill_error.log)."
echo "The same buttons come up in a plain box instead."
exec "$root/scripts/mac/app_dialog.command"
