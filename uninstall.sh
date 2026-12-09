#!/bin/bash
# YoRHa Helper for macOS - uninstaller: stops the helper, removes the login item and puts the wallpaper's
# original files back. Add --all to also delete ~/Library/Application Support/YoRHaHelper (shortcuts, pairing).
set -uo pipefail
DEST="$HOME/Library/Application Support/YoRHaHelper"
WP="${YORHA_WALLPAPER_DIR:-$HOME/Library/Application Support/WallpaperMachine/Library/3830732662}"
LABEL="com.yorha.helper"

launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null && echo "helper stopped"
rm -f "$HOME/Library/LaunchAgents/$LABEL.plist"

if [ -d "$WP/.mac-backup" ]; then
  cp "$WP/.mac-backup/"* "$WP/" && rm -rf "$WP/.mac-backup" "$WP/fonts" && echo "wallpaper restored from backup"
elif [ -f "$WP/main.js" ] && grep -q '\[mac patch\]' "$WP/main.js"; then
  (cd "$WP" && patch -R -p1 -s --no-backup-if-mismatch < "$DEST/wallpaper.patch") && rm -rf "$WP/fonts" && echo "wallpaper patch reverted"
fi

if [ "${1:-}" = "--all" ]; then
  rm -rf "$DEST" && echo "removed $DEST"
fi
echo "Done. Reapply the wallpaper in WallpaperMachine."
