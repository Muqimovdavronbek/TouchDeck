#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP_NAME="touchdeck"
VERSION="1.0.0"
ARCH="$(dpkg --print-architecture 2>/dev/null || echo amd64)"
STAGE_DIR="$ROOT_DIR/build/deb-stage"
DIST_DIR="$ROOT_DIR/dist"
OUT_DEB="$DIST_DIR/${APP_NAME}_${VERSION}_${ARCH}.deb"

echo "[1/4] Compiling native input daemon (touchdeck-inputd)..."
make -C "$ROOT_DIR/native" clean >/dev/null 2>&1 || true
make -C "$ROOT_DIR/native"

echo "[2/4] Preparing package staging tree..."
rm -rf "$STAGE_DIR"
mkdir -p \
    "$STAGE_DIR/DEBIAN" \
    "$STAGE_DIR/usr/lib/touchdeck" \
    "$STAGE_DIR/usr/bin" \
    "$STAGE_DIR/usr/share/applications" \
    "$STAGE_DIR/usr/share/icons/hicolor/scalable/apps" \
    "$STAGE_DIR/etc/udev/rules.d" \
    "$DIST_DIR"

cp -r "$ROOT_DIR/touchdeck" "$STAGE_DIR/usr/lib/touchdeck/"
find "$STAGE_DIR/usr/lib/touchdeck" -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true
find "$STAGE_DIR/usr/lib/touchdeck" -name "*.pyc" -delete 2>/dev/null || true

install -m 0755 "$ROOT_DIR/native/touchdeck-inputd" "$STAGE_DIR/usr/lib/touchdeck/touchdeck-inputd"
install -m 0755 "$ROOT_DIR/bin/touchdeck" "$STAGE_DIR/usr/bin/touchdeck"
install -m 0644 "$ROOT_DIR/packaging/touchdeck.desktop" "$STAGE_DIR/usr/share/applications/touchdeck.desktop"
install -m 0644 "$ROOT_DIR/touchdeck/assets/touchdeck.svg" "$STAGE_DIR/usr/share/icons/hicolor/scalable/apps/touchdeck.svg"
install -m 0644 "$ROOT_DIR/packaging/99-touchdeck.rules" "$STAGE_DIR/etc/udev/rules.d/99-touchdeck.rules"

echo "[3/4] Writing DEBIAN metadata & maintainer scripts..."
cat > "$STAGE_DIR/DEBIAN/control" <<EOF
Package: ${APP_NAME}
Version: ${VERSION}
Section: utils
Priority: optional
Architecture: ${ARCH}
Depends: python3 (>= 3.10), python3-pyqt6, python3-dbus
Recommends: brightnessctl, playerctl, xdotool, wmctrl
Maintainer: TouchDeck Contributors <touchdeck@localhost>
Description: Universal Linux Touchpad Control Panel
 TouchDeck turns your laptop's touchpad into an interactive, fully
 customizable control panel on Wayland and X11. Hold one key to control
 volume, brightness, video scrubbing, and quick shortcut buttons with
 full theme and color customization.
EOF

cat > "$STAGE_DIR/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e

if [ -n "${SUDO_USER:-}" ] && id "$SUDO_USER" >/dev/null 2>&1; then
    usermod -aG input,video "$SUDO_USER" 2>/dev/null || true
fi

if command -v udevadm >/dev/null 2>&1; then
    udevadm control --reload-rules 2>/dev/null || true
    udevadm trigger --subsystem-match=input --action=change 2>/dev/null || true
    udevadm trigger --subsystem-match=backlight --action=change 2>/dev/null || true
    udevadm trigger --sysname-match=uinput --action=change 2>/dev/null || true
fi

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q /usr/share/applications 2>/dev/null || true
fi

if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor 2>/dev/null || true
fi

echo ""
echo "=========================================================="
echo " TouchDeck installed successfully!"
echo " Input & backlight permissions applied immediately."
echo " Launch with: touchdeck"
echo "=========================================================="
exit 0
EOF
chmod 0755 "$STAGE_DIR/DEBIAN/postinst"

cat > "$STAGE_DIR/DEBIAN/postrm" <<'EOF'
#!/bin/sh
set -e
if command -v udevadm >/dev/null 2>&1; then
    udevadm control --reload-rules 2>/dev/null || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q /usr/share/applications 2>/dev/null || true
fi
exit 0
EOF
chmod 0755 "$STAGE_DIR/DEBIAN/postrm"

echo "[4/4] Building ${OUT_DEB}..."
find "$STAGE_DIR" -type d -exec chmod 0755 {} +
chmod 0755 "$STAGE_DIR/DEBIAN/postinst" "$STAGE_DIR/DEBIAN/postrm" \
    "$STAGE_DIR/usr/lib/touchdeck/touchdeck-inputd" "$STAGE_DIR/usr/bin/touchdeck"
dpkg-deb --build --root-owner-group "$STAGE_DIR" "$OUT_DEB"
ls -lh "$OUT_DEB"
echo "Done! Install with: sudo apt install ./${OUT_DEB#$ROOT_DIR/}"
