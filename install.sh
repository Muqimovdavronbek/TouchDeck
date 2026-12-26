#!/usr/bin/env bash
set -euo pipefail

# Universal TouchDeck Linux Installer
# Supports Ubuntu, Debian, Kali, Linux Mint, Pop!_OS, Fedora, Arch, Manjaro, openSUSE

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_LIB="/usr/local/lib/touchdeck"
TARGET_BIN="/usr/local/bin/touchdeck"

if [ "${EUID:-$(id -u)}" -ne 0 ]; then
    echo "Elevating with sudo..."
    exec sudo bash "$0" "$@"
fi

REAL_USER="${SUDO_USER:-$USER}"

echo "==> Detecting package manager and installing dependencies..."
if command -v apt-get >/dev/null 2>&1; then
    apt-get update -qq
    apt-get install -y python3 python3-pyqt6 python3-dbus gcc make
elif command -v dnf >/dev/null 2>&1; then
    dnf install -y python3 python3-pyqt6 python3-dbus gcc make
elif command -v pacman >/dev/null 2>&1; then
    pacman -Sy --needed --noconfirm python python-pyqt6 python-dbus gcc make
elif command -v zypper >/dev/null 2>&1; then
    zypper --non-interactive install python3 python3-qt6 python3-dbus-python gcc make
else
    echo "WARNING: Unknown package manager. Ensure python3, PyQt6, dbus-python, and gcc are installed."
fi

echo "==> Compiling native evdev/uinput daemon..."
make -C "$ROOT_DIR/native" clean >/dev/null 2>&1 || true
make -C "$ROOT_DIR/native"

echo "==> Installing TouchDeck files to $TARGET_LIB..."
rm -rf "$TARGET_LIB"
mkdir -p "$TARGET_LIB"
cp -r "$ROOT_DIR/touchdeck" "$TARGET_LIB/"
find "$TARGET_LIB" -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true
install -m 0755 "$ROOT_DIR/native/touchdeck-inputd" "$TARGET_LIB/touchdeck-inputd"
install -m 0755 "$ROOT_DIR/bin/touchdeck" "$TARGET_BIN"

install -Dm 0644 "$ROOT_DIR/packaging/touchdeck.desktop" /usr/share/applications/touchdeck.desktop
install -Dm 0644 "$ROOT_DIR/touchdeck/assets/touchdeck.svg" /usr/share/icons/hicolor/scalable/apps/touchdeck.svg
install -Dm 0644 "$ROOT_DIR/packaging/99-touchdeck.rules" /etc/udev/rules.d/99-touchdeck.rules

echo "==> Configuring udev rules and user groups for '$REAL_USER'..."
if id "$REAL_USER" >/dev/null 2>&1; then
    usermod -aG input,video "$REAL_USER" || true
fi
udevadm control --reload-rules 2>/dev/null || true
udevadm trigger --subsystem-match=input --action=change 2>/dev/null || true
udevadm trigger --subsystem-match=backlight --action=change 2>/dev/null || true
udevadm trigger --sysname-match=uinput --action=change 2>/dev/null || true
update-desktop-database -q /usr/share/applications 2>/dev/null || true

echo ""
echo "================================================================"
echo "  TouchDeck muvaffaqiyatli o'rnatildi! / Installed successfully!"
echo "  Touchpad va klaviatura ruxsatlari darhol yoqildi!"
echo "  Ishga tushirish: touchdeck"
echo "================================================================"
