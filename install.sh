#!/bin/bash
# YoRHa Helper for macOS - installer.
# Installs the helper into ~/Library/Application Support/YoRHaHelper, starts it at login, and patches the
# YoRHa Terminal wallpaper in WallpaperMachine (a backup of the original files is kept).
# Usage:  ./install.sh            install / update everything
#         ./install.sh --no-patch install the helper only (do not touch the wallpaper files)
set -euo pipefail

SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/Library/Application Support/YoRHaHelper"
WP="${YORHA_WALLPAPER_DIR:-$HOME/Library/Application Support/WallpaperMachine/Library/3830732662}"
LABEL="com.yorha.helper"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
PATCH_WP=1
[ "${1:-}" = "--no-patch" ] && PATCH_WP=0

say()  { printf '\033[1m==> %s\033[0m\n' "$*"; }
fail() { printf '\033[31mERROR: %s\033[0m\n' "$*" >&2; exit 1; }

# 1. What is needed
[ "$(uname)" = "Darwin" ] || fail "macOS only."
PY="$(command -v python3 || true)"
[ -n "$PY" ] && "$PY" -c 'import sys; assert sys.version_info >= (3, 9)' 2>/dev/null \
  || fail "Python 3.9+ not found. Run: xcode-select --install"
command -v swiftc >/dev/null || fail "swiftc not found. Run: xcode-select --install"
PY="$(cd "$(dirname "$PY")" && pwd -P)/$(basename "$PY")"  # absolute path for launchd

# 2. Copy the helper (skip when running from the install folder itself)
say "Installing helper into $DEST"
mkdir -p "$DEST/fonts"
if [ "$SRC" != "$DEST" ]; then
  cp "$SRC/yorha_helper.py" "$SRC/yorha-input.swift" "$SRC/yorha-cal.swift" "$SRC/yorha-cal-Info.plist" \
     "$SRC/wallpaper.patch" "$SRC/uninstall.sh" "$DEST/"
  cp "$SRC"/fonts/* "$DEST/fonts/"
fi

# 3. Build the two small Swift programs
say "Building the text field (yorha-input) and calendar watcher (yorha-cal)"
cd "$DEST"
swiftc -O -o yorha-input yorha-input.swift
swiftc -O -o yorha-cal yorha-cal.swift \
  -Xlinker -sectcreate -Xlinker __TEXT -Xlinker __info_plist -Xlinker yorha-cal-Info.plist

# 4. Start at login (and now). PYTHONUTF8 keeps Thai/Chinese/... text intact under launchd.
say "Starting the helper at login ($PLIST)"
mkdir -p "$HOME/Library/LaunchAgents"
cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array><string>$PY</string><string>$DEST/yorha_helper.py</string></array>
  <key>EnvironmentVariables</key>
  <dict><key>PYTHONUTF8</key><string>1</string><key>LANG</key><string>en_US.UTF-8</string></dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ProcessType</key><string>Background</string>
</dict>
</plist>
EOF
plutil -lint "$PLIST" >/dev/null
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"
for _ in 1 2 3 4 5 6 7 8 9 10; do
  curl -s "http://127.0.0.1:47823/yorha/ping" | grep -q 'YoRHa Helper' && break
  sleep 1
done
curl -s "http://127.0.0.1:47823/yorha/ping" | grep -q 'YoRHa Helper' || fail "The helper did not start. Is port 47823 in use?"
echo "    helper is running on 127.0.0.1:47823"

# 5. Patch the wallpaper
if [ "$PATCH_WP" = 1 ]; then
  if [ ! -f "$WP/main.js" ]; then
    echo "    YoRHa Terminal is not in WallpaperMachine yet ($WP)."
    echo "    Subscribe to it on the Steam Workshop in WallpaperMachine, then run ./install.sh again."
  elif grep -q '\[mac patch\]' "$WP/main.js"; then
    echo "    Wallpaper already patched."
  else
    say "Patching the YoRHa Terminal wallpaper"
    cd "$WP"
    if ! patch -p1 --dry-run -s < "$DEST/wallpaper.patch" >/dev/null; then
      fail "This version of YoRHa Terminal differs from the one the patch was made for. Nothing was changed. The helper still works; music, hardware and apps need no patch."
    fi
    mkdir -p .mac-backup
    cp main.js planner.js style.css .mac-backup/
    patch -p1 -s --no-backup-if-mismatch < "$DEST/wallpaper.patch"
    mkdir -p fonts && cp "$DEST"/fonts/* fonts/
    echo "    patched (originals kept in $WP/.mac-backup)"
  fi
fi

cat <<'EOF'

Done. Next, in WallpaperMachine and in the wallpaper:
  1. Library > YoRHa Terminal > Reapply wallpaper
  2. In the wallpaper: SYSTEM > YORHA HELPER > SWITCH ON, then PAIR
     and type the 6-digit code into the box the Mac shows
  3. Allow the macOS prompts when they appear (Calendar, and Finder for the helper's boxes)
EOF
