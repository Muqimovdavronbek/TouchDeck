"""One-click Linux permission helper using pkexec + udev uaccess rules (no reboot/logout needed)."""

from __future__ import annotations

import getpass
import shutil
import subprocess

UDEV_RULES_CONTENT = (
    '# TouchDeck udev rules — instant non-root access for active console user\n'
    'SUBSYSTEM=="input", KERNEL=="event*", TAG+="uaccess"\n'
    'KERNEL=="uinput", MODE="0660", GROUP="input", TAG+="uaccess", OPTIONS+="static_node=uinput"\n'
    'ACTION=="add|change", SUBSYSTEM=="backlight", TAG+="uaccess", '
    'RUN+="/bin/chgrp video /sys/class/backlight/%k/brightness", '
    'RUN+="/bin/chmod g+w /sys/class/backlight/%k/brightness"\n'
)


def install_input_permissions_gui() -> tuple[bool, str]:
    """Install udev uaccess rules and trigger udevadm via pkexec so touchpad works immediately."""
    pkexec = shutil.which("pkexec")
    if not pkexec:
        return False, "pkexec not found — run the terminal command manually."

    user = getpass.getuser()
    script = (
        "set -e\n"
        "cat > /etc/udev/rules.d/99-touchdeck.rules << 'EOF'\n"
        f"{UDEV_RULES_CONTENT}"
        "EOF\n"
        f"usermod -aG input,video {user} 2>/dev/null || true\n"
        "udevadm control --reload-rules\n"
        "udevadm trigger --subsystem-match=input --action=change\n"
        "udevadm trigger --subsystem-match=backlight --action=change 2>/dev/null || true\n"
        "udevadm trigger --sysname-match=uinput --action=change 2>/dev/null || true\n"
    )
    try:
        res = subprocess.run(
            [pkexec, "sh", "-c", script],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if res.returncode == 0:
            return True, "OK"
        err = (res.stderr or res.stdout or f"Exit code {res.returncode}").strip()
        return False, err
    except Exception as exc:
        return False, str(exc)
