#!/usr/bin/env bash
# Makes the Mirx icon on Linux: an entry in the applications menu and one on the desktop.
# Clicking it opens the pill with its buttons (scripts/mirx_app.py); no terminal.
#   bash scripts/linux/make_app_launcher.sh
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
py="$root/.venv/bin/python"
[ -x "$py" ] || { echo "There is no .venv in $root yet. Make it first (docs/SETUP_SPARK.md)."; exit 1; }
entry="[Desktop Entry]
Type=Application
Name=Mirx
Comment=Mirx: the pill and its buttons
Exec=$py $root/scripts/mirx_app.py
Path=$root
Icon=$root/assets/mirx.png
Terminal=false
Categories=Utility;"
mkdir -p "$HOME/.local/share/applications"
printf '%s\n' "$entry" > "$HOME/.local/share/applications/mirx.desktop"
chmod +x "$HOME/.local/share/applications/mirx.desktop"
desk="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
if [ -d "$desk" ]; then
  printf '%s\n' "$entry" > "$desk/Mirx.desktop"
  chmod +x "$desk/Mirx.desktop"
  gio set "$desk/Mirx.desktop" metadata::trusted true 2>/dev/null || true     # GNOME: allow launching
  echo "Made $desk/Mirx.desktop"
fi
echo "Made $HOME/.local/share/applications/mirx.desktop"
