#!/usr/bin/env bash
# Mirx on the Mac in one step: the app with its buttons ("Play Subway Surfers", "Show the best run").
# Paste this one line into Terminal on the Mac, in the account that has ~/mirx and iPhone Mirroring:
#
#   cd ~/mirx && git fetch origin planner && git show FETCH_HEAD:scripts/mac/install_app.sh | bash
#
# It takes the app's files from the planner branch (the bar, the box, the pill, the button list, the logo and
# the app builder), makes ~/mirx/Mirx.app with a shortcut on the Desktop, and opens it. Nothing is installed
# outside ~/mirx, nothing needs sudo, and it will not run while a game set is being played.
set -euo pipefail
root="${MIRX_HOME:-$HOME/mirx}"
[ -d "$root/.git" ] || { echo "There is no Mirx folder at $root. Set MIRX_HOME to where it is."; exit 1; }
cd "$root"
if pgrep -f "phone_subway_play.py" >/dev/null 2>&1; then
  echo "Subway Surfers is being played right now. Run this again when the set is over."; exit 1
fi
git fetch -q origin planner                 # FETCH_HEAD is planner's newest commit, whatever this clone tracks
files="src/mirx/overlay.py scripts/mirx_app.py scripts/mac/make_app.sh scripts/mac/install_app.sh
  scripts/mac/app_dialog.command scripts/mac/app_pill.command scripts/mac/app_bar.command scripts/mac/mirx_bar.py
  src/mirx/mac_bar.py src/mirx/session_report.py config/app_buttons.json config/report_collector.json assets/mirx.png"
# A copy that is here and differs from the planner's is kept before it is replaced (someone may have been fixing
# it on this Mac): runs/app/backup/<time>/ holds it.
stamp="$(date +%Y%m%d-%H%M%S)"; kept=0
for f in $files; do
  if [ -f "$f" ] && ! git diff --quiet FETCH_HEAD -- "$f" 2>/dev/null; then
    mkdir -p "runs/app/backup/$stamp/$(dirname "$f")" && cp -p "$f" "runs/app/backup/$stamp/$f" && kept=$((kept + 1))
  fi
done
git checkout -q FETCH_HEAD -- $files
if [ "$kept" -gt 0 ]; then echo "$kept file(s) here differed from the planner's and were replaced; the old copies are in runs/app/backup/$stamp."; fi
pkill -f "$root/scripts/mirx_app.py" >/dev/null 2>&1 || true      # a pill from an earlier try, seen or not
mkdir -p runs/app && git rev-parse --short=8 FETCH_HEAD > runs/app/installed_from 2>/dev/null || true
for x in mirx_app.json Mirx.app/; do
  grep -qxF "$x" .git/info/exclude 2>/dev/null || echo "$x" >> .git/info/exclude
done
[ -x "$root/.venv/bin/python" ] || { echo "There is no .venv in $root (docs/SETUP_MAC.md makes it)."; exit 1; }
# Reports of what was run and how it ended stay on this Mac (runs/app/events.jsonl) unless the line that runs
# this installer says MIRX_REPORT_SEND=basic or =full: then that choice is written to mirx_app.json here, and each
# run's outcome is also sent to the Mirx collector (docs/EVENT_LOG.md says what is in it). =off takes it out again.
if [ -n "${MIRX_REPORT_SEND:-}" ]; then
  "$root/.venv/bin/python" - "$MIRX_REPORT_SEND" <<'PY'
import json, pathlib, sys
p = pathlib.Path("mirx_app.json")
try:
    d = json.loads(p.read_text(encoding="utf-8-sig"))
except Exception:
    d = {}
env = d.setdefault("env", {})
if sys.argv[1] in ("basic", "full"):
    env["MIRX_REPORT_SEND"] = sys.argv[1]
else:
    env.pop("MIRX_REPORT_SEND", None)
p.write_text(json.dumps(d, indent=1) + "\n", encoding="utf-8")
print("Reports of each run:", "sent to the Mirx collector at level " + sys.argv[1] if sys.argv[1] in ("basic", "full") else "kept on this Mac only")
PY
fi
py=""                                       # the pill is drawn with Tk 8.6 or newer: the first Python here that has it
for c in "$root/.venv/bin/python" "$HOME"/.local/bin/python3.1[0-9] "$HOME"/.local/share/uv/python/*/bin/python3 \
         /Library/Frameworks/Python.framework/Versions/Current/bin/python3 /opt/homebrew/bin/python3 /usr/local/bin/python3; do
  if [ -x "$c" ] && "$c" -c "import tkinter, sys; sys.exit(0 if tkinter.TkVersion >= 8.6 else 1)" >/dev/null 2>&1; then py="$c"; break; fi
done
mkdir -p runs/app
# What Mirx.app opens. The default is the Mirx bar: small, no window frame, one Play/Stop button and an X, drawn
# with AppKit and run from Terminal, which already holds the permissions the game needs, so macOS asks for
# nothing new. If the bar cannot be drawn the Tk pill comes up, and if that cannot either, a plain macOS box.
# MIRX_APP_MODE can ask for one by name:
#   bar    the Mirx bar (scripts/mac/mirx_bar.py)      tpill  the Tk pill, from Terminal
#   dialog the plain box                               pill   the app draws the Tk pill itself (needs its own permissions)
#   app    the Mirx bar with no Terminal window (macOS asks once for Screen Recording and Accessibility for Mirx)
want="${MIRX_APP_MODE:-bar}"
[ -n "$py" ] && printf '%s\n' "$py" > runs/app/pill_python
if [ "$want" = "pill" ] && [ -n "$py" ]; then
  MIRX_APP_PYTHON="$py" MIRX_APP_MODE=pill bash scripts/mac/make_app.sh "$root"
  how="the pill, drawn by $py (macOS will ask for Screen Recording and Accessibility for Mirx.app)"
elif [ "$want" = "tpill" ] && [ -n "$py" ]; then
  MIRX_APP_MODE=tpill bash scripts/mac/make_app.sh "$root"
  how="the Mirx pill with its buttons, drawn by $py, run from Terminal"
elif [ "$want" = "dialog" ]; then
  MIRX_APP_MODE=dialog bash scripts/mac/make_app.sh "$root"
  how="a small box with the buttons, run from Terminal"
elif [ "$want" = "app" ]; then
  MIRX_APP_MODE=app bash scripts/mac/make_app.sh "$root"
  how="the Mirx bar, by itself with no Terminal window (on the first Play macOS asks you for Screen Recording and Accessibility for Mirx)"
else
  MIRX_APP_MODE=bar bash scripts/mac/make_app.sh "$root"
  how="the Mirx bar at the top of the screen (Play, Stop and X), run from Terminal"
fi
touch "$root/Mirx.app"                      # Finder reads the icon again
ln -sfn "$root/Mirx.app" "$HOME/Desktop/Mirx.app" 2>/dev/null || true
echo "Mirx.app is in $root, with a shortcut on the Desktop. It opens as: $how."
if [ "${MIRX_NO_OPEN:-0}" != "1" ]; then
  open "$root/Mirx.app"
  echo "It is open. Click Play Subway Surfers, then take your hand off the mouse. It plays until you click Stop."
  echo "(iPhone Mirroring must be open on the game.)"
fi
