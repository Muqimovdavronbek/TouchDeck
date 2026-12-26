<div align="center">

<img src="docs/images/hero-banner.png" alt="TouchDeck Banner" width="100%"/>

# TouchDeck — Linux uchun Touchpad Boshqaruv Paneli

**Noutbukingiz touchpad’ini istalgan Linux tizimida (Wayland va X11) to‘liq sozlanadigan boshqaruv paneliga aylantiring.**
Bitta tugmani (`Chap Ctrl`) bosib turing — ovoz, yorqinlik, videoni o‘tkazish va tezkor tugmalar barmog‘ingiz ostida. Qo‘yib yuborsangiz, yana oddiy touchpad!

[![Yuklab olish (.deb)](https://img.shields.io/badge/YUKLAB%20OLISH-TOUCHDECK%20(.deb)-FF6B35?style=for-the-badge&logo=linux&logoColor=white)](https://github.com/Muqimovdavronbek/TouchDeck/releases/latest)

[English](README.md) · **O‘zbekcha** · [Русский](README.ru.md)

</div>

---

## ✨ Imkoniyatlar

- **O‘ng slayder:** Ovozni boshqarish (`PipeWire / wpctl`, `PulseAudio / pactl`, `ALSA / amixer`).
- **Chap slayder:** Ekran yorqinligini boshqarish (`GNOME D-Bus`, `KDE PowerDevil`, `brightnessctl`, `sysfs`, `xrandr`).
- **Pastki bar:** Videoni oldinga/orqaga o‘tkazish (`MPRIS2 D-Bus` + klaviatura fallback — YouTube, brauzerlar, VLC, MPV, Spotify’da ishlaydi) yoki ish stollarini almashtirish.
- **Tepa qator (1–6 ta tugma):** Text Editor, Skrinshot, Ish stoli, Play/Pauza, Ovozsiz, Terminal, Brauzer, Fayllar, Ekranni qulflash yoki istalgan **maxsus buyruq / klaviatura kombinatsiyasi**.
- **To‘liq Dizayn va Ranglar Sozlamasi:**
  - 7 ta tayyor mavzu (*Ubuntu Quyosh, Tungi Neon, Shisha, Zumrad, Kiberpank, Nord Arktika, Yorug‘ Shisha*).
  - **18 ta alohida rang tanlagich (Color Picker)**, shaffoflik, burchak yumaloqligi, nur effekti, o‘lcham va ekrandagi pozitsiya.
- **1 bosishda ruxsat berish (`uaccess`):** Tizimni qayta yoqmasdan darhol touchpad orqali ishlaydi!

## 📸 Skrinshotlar

<p align="center">
  <img src="docs/images/hud-themes.png" alt="Mavzular" width="95%"/>
  <br/><br/>
  <img src="docs/images/settings-general.png" alt="Umumiy sozlamalar" width="90%"/>
  <br/><br/>
  <img src="docs/images/settings-design.png" alt="Dizayn va ranglar" width="90%"/>
</p>

## 🚀 O‘rnatish

### Ubuntu / Debian / Kali / Linux Mint (`.deb`)
[Releases](https://github.com/Muqimovdavronbek/TouchDeck/releases/latest) bo‘limidan `touchdeck_1.0.0_amd64.deb` faylini yuklab oling va terminalga bitta qator yozing:

```bash
sudo apt install ./touchdeck_1.0.0_amd64.deb
```

### Barcha boshqa Linux tizimlari (Fedora, Arch, Manjaro, openSUSE va h.k.)
```bash
git clone https://github.com/Muqimovdavronbek/TouchDeck.git
cd TouchDeck
./install.sh
```

Ishga tushirish:
```bash
touchdeck
```
