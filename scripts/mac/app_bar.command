#!/bin/bash
# Mirx on the Mac: the bar with its buttons (scripts/mac/mirx_bar.py). Mirx.app opens this file in Terminal, so
# the game runs with the permissions Terminal already has (Screen Recording and Accessibility).
# If the bar cannot be drawn on this Mac, the same buttons come up in a plain macOS box instead.
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$root" || exit 1
py="${MIRX_PYTHON:-$root/.venv/bin/python}"
mkdir -p runs/app
# One Mirx at a time: an earlier bar or box is closed, unless it is in the middle of a set.
kill_tree() { local c; for c in $(pgrep -P "$1" 2>/dev/null); do kill_tree "$c"; done; kill "$1" >/dev/null 2>&1; }
# (The patterns name exactly how Mirx itself is started, so nothing else that mentions these files is touched.)
others="$( { pgrep -f '^/bin/bash [^ ]*scripts/mac/app_(pill|bar|dialog)\.command$'; pgrep -f '[Pp]ython[0-9.]* [^ ]*scripts/(mac/mirx_bar|mirx_app)\.py( |$)'; } 2>/dev/null | grep -vx "$$" | sort -u)"
if [ -n "$others" ] && pgrep -f "phone_subway_play.py" >/dev/null 2>&1; then
  echo "Mirx is already open and a set is running. Use that one."; exit 0
fi
for old in $others; do kill_tree "$old"; done
"$py" scripts/mac/mirx_bar.py 2> >(tee runs/app/bar_error.log >&2)
code=$?
[ "$code" -eq 0 ] && exit 0
echo
echo "The Mirx bar did not start on this Mac (code $code; the reason is above and in runs/app/bar_error.log)."
echo "The same buttons come up in a plain box instead."
exec "$root/scripts/mac/app_dialog.command"
