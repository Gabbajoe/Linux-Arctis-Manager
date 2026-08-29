# v3 tray alternatives prototypes

These prototypes are intentionally separate from the production v3 systray.

## Native StatusNotifier/dbusmenu

The native prototype exposes only standard menu rows, a Hardware EQ submenu,
Open and Quit. KDE, GNOME AppIndicator extensions and XFCE are responsible for
rendering, positioning and dismissing the menu.

Run it from the repository venv while `lam-daemon` is active:

```bash
uv run python prototypes/native-tray-menu/native_tray_menu.py
```

It registers a second tray icon and does not stop the production systray.

## Plasma 6 widget

The Plasma prototype uses `PlasmoidItem`, so Plasma owns the popup window. It
uses KDE's QML D-Bus module to read v3 status/settings and change the hardware
EQ preset.

Install for the current user:

```bash
kpackagetool6 --type Plasma/Applet --install prototypes/plasma-widget/package
```

Update an existing prototype installation:

```bash
kpackagetool6 --type Plasma/Applet --upgrade prototypes/plasma-widget/package
```

Then add **Arctis Manager Prototype** through Plasma's Add Widgets dialog, or
test it in a window with:

```bash
plasmawindowed org.linuxarctismanager.prototype
```

Remove it with:

```bash
kpackagetool6 --type Plasma/Applet --remove org.linuxarctismanager.prototype
```

The `org.kde.plasma.workspace.dbus` QML module is KDE-specific. The widget is a
KDE frontend, while the native menu is the cross-desktop prototype.
