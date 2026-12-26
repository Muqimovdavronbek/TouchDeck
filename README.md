<div align="center">

<img src="docs/images/hero-banner.png" alt="TouchDeck Hero Banner" width="100%"/>

<br/>

# TouchDeck for Linux

**Turn your laptop's touchpad into a customizable glassmorphic control panel on any Linux distro (Wayland & X11).**
Hold one key — volume, brightness, video scrubbing, and your favorite shortcuts are right under your finger. Let go, and it's a normal touchpad again.

[![Download .deb](https://img.shields.io/badge/DOWNLOAD-TOUCHDECK%20FOR%20LINUX%20(.deb)-FF6B35?style=for-the-badge&logo=linux&logoColor=white)](https://github.com/Muqimovdavronbek/TouchDeck/releases/latest)
[![Version](https://img.shields.io/badge/v1.0.0-7C3AED?style=for-the-badge)](https://github.com/Muqimovdavronbek/TouchDeck/releases)
[![Wayland & X11](https://img.shields.io/badge/Wayland%20%26%20X11-10B981?style=for-the-badge)](#compatibility)
[![License: MIT](https://img.shields.io/badge/License-MIT-3B82F6?style=for-the-badge)](LICENSE)

**English** · [O‘zbekcha](README.uz.md) · [Русский](README.ru.md)

</div>

---

## ✨ Features

- **Hold One Key (`Left Ctrl` or any custom key):**
  - **Right Slider — Volume:** Smoothly adjusts system volume via `PipeWire (wpctl)` → `PulseAudio (pactl)` → `ALSA (amixer)`.
  - **Left Slider — Brightness:** Smoothly adjusts backlight via `GNOME D-Bus` → `KDE PowerDevil` → `brightnessctl` → `/sys/class/backlight` → `xrandr`.
  - **Bottom Bar — Video Scrubbing:** Scrubs YouTube, browsers, VLC, MPV, Spotify (`MPRIS2 D-Bus` + `uinput` fallback), or switches workspaces/windows.
  - **Top Row — 1–6 Quick Shortcut Buttons:** Text Editor, Screenshot, Show Desktop, Play/Pause, Mute, Terminal, Browser, Files, Lock Screen, or **any custom Shell command / keyboard shortcut**.
- **Full Theme & Color Customization:**
  - **7 Built-in Presets:** *Ubuntu Sunset*, *Midnight Neon*, *Frosted Glass*, *Emerald*, *Cyberpunk*, *Nord Arctic*, *Light Glass*.
  - **18 Individual Color Pickers:** Customize panel background, border, ambient glow, 2-stop brightness & volume gradients, scrub bar, buttons, text, icons, and finger indicator dot.
  - Fine-tune opacity, corner radius, panel scale, slider width, animation speed, and HUD screen position (7 positions + X/Y offsets).
- **Zero-Lag Native C Input Daemon (`touchdeck-inputd`):**
  - Direct Linux kernel `evdev` + `uinput` + `inotify` hot-plug — works identically on **Wayland & X11** across Synaptics, ELAN, Alps, I2C-HID, and Apple touchpads.
  - Freezes cursor (`EVIOCGRAB`) only while active and automatically releases on exit (`PR_SET_PDEATHSIG`).
  - Never interferes with normal keyboard combos (`Ctrl+C`, `Ctrl+V`, `Ctrl+T`).
- **3 Built-in Languages:** O‘zbekcha, English, Русский.

---

## 🎨 Themes & Screenshots

### Theme Presets (and full custom color control)
<p align="center">
  <img src="docs/images/hud-themes.png" alt="TouchDeck Themes" width="95%"/>
</p>

### Settings — General & Live Interactive Preview
<p align="center">
  <img src="docs/images/settings-general.png" alt="TouchDeck General Settings" width="90%"/>
</p>

### Settings — Design & All 18 Custom Colors
<p align="center">
  <img src="docs/images/settings-design.png" alt="TouchDeck Design Settings" width="90%"/>
</p>

### Settings — Customizable Shortcut Buttons
<p align="center">
  <img src="docs/images/settings-buttons.png" alt="TouchDeck Buttons Settings" width="90%"/>
</p>

---

## 🚀 Installation

### Option 1: Ubuntu / Debian / Kali / Linux Mint / Pop!_OS (`.deb`)
Download `touchdeck_1.0.0_amd64.deb` from [Releases](https://github.com/Muqimovdavronbek/TouchDeck/releases/latest) and run one line:

```bash
sudo apt install ./touchdeck_1.0.0_amd64.deb
```

### Option 2: Universal Linux Installer (Fedora, Arch, Manjaro, openSUSE, Ubuntu, etc.)
```bash
git clone https://github.com/Muqimovdavronbek/TouchDeck.git
cd TouchDeck
./install.sh
```

> Uses `udev` `TAG+="uaccess"` rules so touchpad & backlight permissions apply **immediately** — no reboot required!

### Option 3: Run Directly from Source
```bash
make -C native
./bin/touchdeck
```

---

## 🖥️ Compatibility

| Layer | Supported Backends |
| :--- | :--- |
| **Distros** | Ubuntu, Debian, Kali, Linux Mint, Pop!_OS, Fedora, Arch, Manjaro, openSUSE |
| **Display Server** | Wayland (GNOME, KDE, Hyprland, Sway) & X11 (XFCE, Cinnamon, i3, MATE) |
| **Audio** | PipeWire (`wpctl`), PulseAudio (`pactl`), ALSA (`amixer`) |
| **Brightness** | GNOME D-Bus, KDE PowerDevil D-Bus, `brightnessctl`, sysfs backlight, `xrandr` |
| **Media / Video** | MPRIS2 D-Bus, `playerctl`, `uinput` / `xdotool` fallback |

---

## 🧪 Running Tests & Building `.deb`

```bash
# Compile native C input daemon
make -C native

# Run full unit + daemon + headless GUI test suite
python3 tests/test_touchdeck.py

# Build Debian package
./packaging/build_deb.sh
```

---

## 📄 License

Licensed under the [MIT License](LICENSE).
