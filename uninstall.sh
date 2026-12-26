#!/usr/bin/env bash
set -euo pipefail

if [ "${EUID:-$(id -u)}" -ne 0 ]; then
    exec sudo bash "$0" "$@"
fi

rm -rf /usr/local/lib/touchdeck /usr/local/bin/touchdeck
rm -f /usr/share/applications/touchdeck.desktop
rm -f /usr/share/icons/hicolor/scalable/apps/touchdeck.svg
rm -f /etc/udev/rules.d/99-touchdeck.rules
udevadm control --reload-rules 2>/dev/null || true
update-desktop-database -q /usr/share/applications 2>/dev/null || true

echo "TouchDeck removed cleanly."
