#!/bin/bash
# Mirx's buttons on a Mac that has no modern Tk to draw the pill with: the same two buttons in a plain macOS box.
# Mirx.app opens this file in Terminal, so the game runs with the permissions Terminal already has
# (Screen Recording and Accessibility) and its output can be read in that window.
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$root" || exit 1
py="${MIRX_PYTHON:-$root/.venv/bin/python}"
icon="$root/Mirx.app/Contents/Resources/mirx.icns"; [ -f "$icon" ] || icon=""
mkdir -p runs/app
# One Mirx box at a time: a box from an earlier start (its loop and the box on the screen) is closed,
# unless it is in the middle of a set.
kill_tree() { local c; for c in $(pgrep -P "$1" 2>/dev/null); do kill_tree "$c"; done; kill "$1" >/dev/null 2>&1; }
others="$( { pgrep -f '^/bin/bash [^ ]*scripts/mac/app_(pill|bar|dialog)\.command$'; pgrep -f '[Pp]ython[0-9.]* [^ ]*scripts/(mac/mirx_bar|mirx_app)\.py( |$)'; } 2>/dev/null | grep -vx "$$" | sort -u)"
if [ -n "$others" ] && pgrep -f "phone_subway_play.py" >/dev/null 2>&1; then
  echo "Mirx is already open and a set is running. Use that window."; exit 0
fi
for old in $others; do kill_tree "$old"; done
clean() { printf '%s' "$1" | LC_ALL=C tr -cd '[:alnum:][:space:].,:;()/%_+-' | tr '\n' ' ' | cut -c1-220; }
ask() {
  "${MIRX_OSASCRIPT:-/usr/bin/osascript}" - "$1" "$icon" <<'OSA'
on run argv
  set msg to item 1 of argv
  set iconPath to item 2 of argv
  set theButtons to {"Quit", "Show the best run", "Play Subway Surfers"}
  tell me to activate
  try
    if iconPath is not "" then
      set r to display dialog msg with title "Mirx" buttons theButtons default button 3 with icon (POSIX file iconPath)
    else
      set r to display dialog msg with title "Mirx" buttons theButtons default button 3
    end if
    return button returned of r
  on error
    return "Quit"
  end try
end run
OSA
}
# The player sends its swipes only while iPhone Mirroring is the front app, and clicking a button in the
# Mirx box takes the front spot away from it. So before a set the phone window is brought forward again.
# Mirx never opens iPhone Mirroring by itself: when it is not running, the box says so and waits.
PHONE_APP="com.apple.ScreenContinuity"
lsapp() { "${MIRX_LSAPPINFO:-/usr/bin/lsappinfo}" "$@" 2>/dev/null; }
phone_running() {
  "${MIRX_PGREP:-/usr/bin/pgrep}" -f "/iPhone Mirroring.app/" >/dev/null 2>&1 && return 0
  lsapp list | grep -q "$PHONE_APP"
}
front_app() {   # some macOS versions print lines of "[ NULL ]" around the one that matters
  lsapp info -only bundleid "$(lsapp front)" | sed -n -e 's/.*[Bb]undle[A-Za-z]*"*="\([^"]*\)".*/\1/p' | head -1
}
phone_is_front() { [ "$(front_app)" = "$PHONE_APP" ]; }
wait_front() {                                   # $1 = how many looks, 0.2 seconds apart
  local n=0
  while [ "$n" -lt "$1" ]; do
    phone_is_front && { sleep 0.4; return 0; }
    sleep 0.2; n=$((n + 1))
  done
  return 1
}
phone_forward() {
  "${MIRX_OPEN:-/usr/bin/open}" -b "$PHONE_APP" 2>/dev/null
  if [ -z "$(front_app)" ]; then sleep 1.5; return 0; fi     # cannot tell what is in front: the player checks
  wait_front 20 && return 0                                   # up to 4 seconds
  echo "iPhone Mirroring did not come to the front by itself (in front now: $(front_app))."
  echo "Click iPhone Mirroring in the Dock: the set starts as soon as it is in front."
  wait_front 150 && return 0                                  # up to 30 more seconds for that click
  return 1
}
said="Click a button. After Play Subway Surfers, click iPhone Mirroring in the Dock if the game does not start."
echo "Mirx: the buttons are in a small box titled Mirx. Closing this window ends Mirx."
while true; do
  choice="$(ask "$said")"
  case "$choice" in
    "Play Subway Surfers")
      echo; echo "=== Play Subway Surfers: a set of 3 runs ($(date '+%H:%M:%S')). Take the mouse and it waits."
      if phone_running; then
        echo "Bringing iPhone Mirroring to the front."
        phone_forward
      else
        echo "iPhone Mirroring does not look open. Mirx does not open it by itself."
      fi
      "$py" scripts/mac/phone_subway_play.py --allow-iphone-mirror --runs 3 2>&1 | tee runs/app/subway.log
      code=${PIPESTATUS[0]}
      why="$(grep -E '^(FAIL|refused|ERROR)' runs/app/subway.log | tail -1)"
      if [ "$code" -eq 0 ] && [ -z "$why" ]; then
        said="The set is over. $(clean "$(grep -v '^[[:space:]]*$' runs/app/subway.log | tail -1)")"
      else
        said="Subway Surfers did not run: $(clean "${why:-it stopped with code $code}"). Click Play Subway Surfers, then click iPhone Mirroring in the Dock."
      fi
      ;;
    "Show the best run")
      if [ -f runs/subway/best_run.mp4 ]; then open runs/subway/best_run.mp4; said="Click a button."
      else said="There is no best-run video yet (runs/subway/best_run.mp4)."; fi
      ;;
    *) echo "Mirx closed."; exit 0 ;;
  esac
done
