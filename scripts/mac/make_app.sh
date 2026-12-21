#!/usr/bin/env bash
# Makes Mirx.app on the Mac: an app you can click in Applications or keep in the Dock.
# It opens the pill with its buttons (scripts/mirx_app.py); no Terminal window.
#   bash scripts/mac/make_app.sh            (into ~/Applications)
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
venv="$root/.venv/bin/python"
[ -x "$venv" ] || { echo "There is no .venv in $root yet. Make it first (docs/SETUP_MAC.md)."; exit 1; }
py="${MIRX_APP_PYTHON:-$venv}"      # the pill needs Tk: another Python that has it can be given here
mode="${MIRX_APP_MODE:-pill}"        # pill: the app draws the pill itself (macOS then asks for its own permissions).
                                     # tpill: the same pill, run from Terminal. bar: the AppKit bar. dialog: a plain box
                                     # app: Mirx.app runs the bar itself, no Terminal (needs its own two permissions)
if [ "$mode" = "pill" ]; then
  "$py" -c "import tkinter" 2>/dev/null || { echo "$py has no Tk. Set MIRX_APP_PYTHON to a Python that has it, or MIRX_APP_MODE=dialog."; exit 1; }
fi
dest="${1:-$HOME/Applications}"
app="$dest/Mirx.app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
if [ "$mode" = "pill" ]; then
cat > "$app/Contents/MacOS/Mirx" <<SH
#!/bin/bash
cd "$root"
export MIRX_PYTHON="$venv"
exec "$py" "$root/scripts/mirx_app.py" >> "$root/runs/app_launch.log" 2>&1
SH
elif [ "$mode" = "app" ]; then       # Mirx.app runs the bar by itself: no Terminal window. macOS then asks the person
cat > "$app/Contents/MacOS/Mirx" <<SH    # once for Screen Recording and Accessibility for Mirx (the bar says so on Play).
#!/bin/bash
cd "$root"
mkdir -p "$root/runs/app"
export MIRX_BAR_STANDALONE=1
"$venv" "$root/scripts/mac/mirx_bar.py" >> "$root/runs/app/bar.log" 2>&1
SH
else                                 # Terminal runs the buttons, so the game keeps the permissions Terminal has
first="app_dialog.command"; [ "$mode" = "bar" ] && first="app_bar.command"; [ "$mode" = "tpill" ] && first="app_pill.command"
cat > "$app/Contents/MacOS/Mirx" <<SH
#!/bin/bash
cd "$root"
chmod +x "$root/scripts/mac/app_dialog.command" "$root/scripts/mac/app_bar.command" "$root/scripts/mac/app_pill.command" 2>/dev/null
exec /usr/bin/open -a Terminal "$root/scripts/mac/$first"
SH
fi
chmod +x "$app/Contents/MacOS/Mirx"
mkdir -p "$root/runs"
cat > "$app/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>Mirx</string>
  <key>CFBundleIdentifier</key><string>dev.mirx.app</string>
  <key>CFBundleExecutable</key><string>Mirx</string>
  <key>CFBundleIconFile</key><string>mirx</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleVersion</key><string>0.1.0</string>
  <key>LSUIElement</key><true/>
</dict></plist>
PLIST
if command -v sips >/dev/null && command -v iconutil >/dev/null; then      # the icon, from assets/mirx.png
  set +e
  tmp="$(mktemp -d)/mirx.iconset"; mkdir -p "$tmp"
  for s in 16 32 128 256 512; do
    sips -z $s $s "$root/assets/mirx.png" --out "$tmp/icon_${s}x${s}.png" >/dev/null 2>&1
  done
  iconutil -c icns "$tmp" -o "$app/Contents/Resources/mirx.icns" >/dev/null 2>&1
  set -e
fi
echo "Made $app. Open it from Finder, or drag it to the Dock."
