<div align="center">

<img src="docs/images/hero-banner.png" alt="TouchDeck Banner" width="100%"/>

# TouchDeck для Linux

**Превратите тачпад ноутбука в настраиваемую панель управления на любом дистрибутиве Linux (Wayland и X11).**
Удерживайте одну клавишу (`Левый Ctrl`) — громкость, яркость, перемотка видео и быстрые кнопки прямо под пальцем.

[![Скачать (.deb)](https://img.shields.io/badge/СКАЧАТЬ-TOUCHDECK%20(.deb)-FF6B35?style=for-the-badge&logo=linux&logoColor=white)](https://github.com/Muqimovdavronbek/TouchDeck/releases/latest)

[English](README.md) · [O‘zbekcha](README.uz.md) · **Русский**

</div>

---

## ✨ Возможности

- **Правый слайдер:** Громкость (`wpctl`, `pactl`, `amixer`).
- **Левый слайдер:** Яркость экрана (`GNOME D-Bus`, `KDE PowerDevil`, `brightnessctl`, `sysfs`, `xrandr`).
- **Нижняя полоса:** Перемотка видео (`MPRIS2` + клавиатура) или переключение рабочих столов/окон.
- **Верхний ряд (1–6 кнопок):** Редактор, Скриншот, Рабочий стол, Плей/Пауза, Без звука, Терминал, Браузер, Файлы, Блокировка или любая своя команда.
- **Полная настройка дизайна:** 7 готовых тем, **18 отдельных цветов**, прозрачность, скругление, масштаб, позиция HUD.

## 📸 Скриншоты

<p align="center">
  <img src="docs/images/hud-themes.png" alt="Темы" width="95%"/>
  <br/><br/>
  <img src="docs/images/settings-design.png" alt="Настройки дизайна" width="90%"/>
</p>

## 🚀 Установка

### Ubuntu / Debian / Kali / Mint (`.deb`)
```bash
sudo apt install ./touchdeck_1.0.0_amd64.deb
```

### Другие дистрибутивы Linux (Fedora, Arch, openSUSE и др.)
```bash
git clone https://github.com/Muqimovdavronbek/TouchDeck.git
cd TouchDeck
./install.sh
```
