#!/usr/bin/env bash
# Mirx on the Mac in one step: the app with its buttons ("Play Subway Surfers", "Show the best run").
# Paste this one line into Terminal on the Mac, in the account that has ~/mirx and iPhone Mirroring:
#
#   cd ~/mirx && git fetch origin planner && git show FETCH_HEAD:scripts/mac/install_app.sh | bash
#
# It takes five files from the planner branch (the pill, the app shell, the button list, the logo and the
# app builder), makes ~/mirx/Mirx.app with a shortcut on the Desktop, and opens it. Nothing is installed
# outside ~/mirx, nothing needs sudo, and it will not run while a game set is being played.
set -euo pipefail
root="${MIRX_HOME:-$HOME/mirx}"
[ -d "$root/.git" ] || { echo "There is no Mirx folder at $root. Set MIRX_HOME to where it is."; exit 1; }
cd "$root"
if pgrep -f "phone_subway_play.py" >/dev/null 2>&1; then
  echo "Subway Surfers is being played right now. Run this again when the set is over."; exit 1
fi
git fetch -q origin planner                 # FETCH_HEAD is planner's newest commit, whatever this clone tracks
git checkout -q FETCH_HEAD -- src/mirx/overlay.py scripts/mirx_app.py scripts/mac/make_app.sh \
    scripts/mac/install_app.sh config/app_buttons.json assets/mirx.png
for x in mirx_app.json Mirx.app/; do
  grep -qxF "$x" .git/info/exclude 2>/dev/null || echo "$x" >> .git/info/exclude
done
[ -x "$root/.venv/bin/python" ] || { echo "There is no .venv in $root (docs/SETUP_MAC.md makes it)."; exit 1; }
py=""                                       # the pill is drawn with Tk: the first Python here that has it
for c in "$root/.venv/bin/python" /Library/Frameworks/Python.framework/Versions/Current/bin/python3 \
         /opt/homebrew/bin/python3 /usr/local/bin/python3 /usr/bin/python3; do
  if [ -x "$c" ] && "$c" -c "import tkinter" >/dev/null 2>&1; then py="$c"; break; fi
done
[ -n "$py" ] || { echo "No Python with Tk on this Mac, so the pill cannot be drawn. Nothing was changed outside ~/mirx."; exit 2; }
MIRX_APP_PYTHON="$py" bash scripts/mac/make_app.sh "$root"
touch "$root/Mirx.app"                      # Finder reads the icon again
ln -sfn "$root/Mirx.app" "$HOME/Desktop/Mirx.app" 2>/dev/null || true
mkdir -p runs/app
echo "Mirx.app is in $root, with a shortcut on the Desktop. The pill is drawn by $py."
if [ "${MIRX_NO_OPEN:-0}" != "1" ]; then
  open "$root/Mirx.app"
  echo "It is open: the pill is at the top of the screen. Click Play Subway Surfers (iPhone Mirroring must be open on the game)."
fi
