#!/bin/bash
# Mirx's buttons on a Mac that has no modern Tk to draw the pill with: the same two buttons in a plain macOS box.
# Mirx.app opens this file in Terminal, so the game runs with the permissions Terminal already has
# (Screen Recording and Accessibility) and its output can be read in that window.
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$root" || exit 1
py="${MIRX_PYTHON:-$root/.venv/bin/python}"
icon="$root/Mirx.app/Contents/Resources/mirx.icns"; [ -f "$icon" ] || icon=""
mkdir -p runs/app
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
said="Click a button."
echo "Mirx: the buttons are in a small box titled Mirx. Closing this window ends Mirx."
while true; do
  choice="$(ask "$said")"
  case "$choice" in
    "Play Subway Surfers")
      echo; echo "=== Play Subway Surfers: a set of 3 runs ($(date '+%H:%M:%S')). Take the mouse and it waits."
      "$py" scripts/mac/phone_subway_play.py --allow-iphone-mirror --runs 3 2>&1 | tee runs/app/subway.log
      code=${PIPESTATUS[0]}
      why="$(grep -E '^(FAIL|refused|ERROR)' runs/app/subway.log | tail -1)"
      if [ "$code" -eq 0 ] && [ -z "$why" ]; then
        said="The set is over. $(clean "$(grep -v '^[[:space:]]*$' runs/app/subway.log | tail -1)")"
      else
        said="Subway Surfers did not run: $(clean "${why:-it stopped with code $code}"). iPhone Mirroring must be open on the game."
      fi
      ;;
    "Show the best run")
      if [ -f runs/subway/best_run.mp4 ]; then open runs/subway/best_run.mp4; said="Click a button."
      else said="There is no best-run video yet (runs/subway/best_run.mp4)."; fi
      ;;
    *) echo "Mirx closed."; exit 0 ;;
  esac
done
