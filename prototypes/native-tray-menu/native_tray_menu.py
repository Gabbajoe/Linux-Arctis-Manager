#!/usr/bin/env python3
"""Standalone v3 native StatusNotifier/dbusmenu prototype."""

import asyncio
import json
import os
import shutil
import signal as unix_signal
import subprocess

from dbus_next.aio import MessageBus
from dbus_next.constants import PropertyAccess
from dbus_next.service import ServiceInterface, Variant, dbus_property, method, signal
from PySide6.QtWidgets import QApplication

from linux_arctis_manager.gui.sni_item import _pixmap_to_sni
from linux_arctis_manager.gui.ui_utils import get_icon_pixmap

LAM_BUS = 'name.giacomofurlan.ArctisManager.Next'
STATUS_PATH = '/name/giacomofurlan/ArctisManager/Next/Status'
STATUS_IFACE = f'{LAM_BUS}.Status'
SETTINGS_PATH = '/name/giacomofurlan/ArctisManager/Next/Settings'
SETTINGS_IFACE = f'{LAM_BUS}.Settings'

EQ_ITEMS = {21: (0, 'Flat'), 22: (1, 'Bass Boost'), 23: (2, 'Focus'),
            24: (3, 'Smiley'), 25: (4, 'Custom')}


def menu_item(item_id: int, label: str = '', *, enabled: bool = True,
              children: list | None = None, separator: bool = False,
              checked: bool | None = None) -> Variant:
    props: dict[str, Variant] = {}
    if separator:
        props['type'] = Variant('s', 'separator')
    else:
        props.update({'label': Variant('s', label),
                      'enabled': Variant('b', enabled),
                      'visible': Variant('b', True)})
    if children is not None:
        props['children-display'] = Variant('s', 'submenu')
    if checked is not None:
        props['toggle-type'] = Variant('s', 'radio')
        props['toggle-state'] = Variant('i', 1 if checked else 0)
    return Variant('(ia{sv}av)', [item_id, props, children or []])


class NativeMenu(ServiceInterface):
    def __init__(self, app: 'Prototype') -> None:
        super().__init__('com.canonical.dbusmenu')
        self.app = app
        self.revision = 1

    def eq_children(self) -> list:
        eq = self.app.summary.get('preset_index', 0)
        return [
            menu_item(item_id, label, checked=(index == eq))
            for item_id, (index, label) in EQ_ITEMS.items()
        ]

    def layout(self, parent_id: int = 0) -> list:
        s = self.app.summary
        if parent_id == 20:
            return [20, {'children-display': Variant('s', 'submenu')}, self.eq_children()]

        children = [
            menu_item(1, s.get('device', 'Arctis Manager'), enabled=False),
            menu_item(2, f"Battery: {s.get('battery', '—')}", enabled=False),
            menu_item(3, f"Microphone: {s.get('mic', '—')}", enabled=False),
            menu_item(4, f"Hardware EQ: {s.get('preset', '—')}", enabled=False),
            menu_item(10, separator=True),
            menu_item(20, 'Hardware EQ', children=self.eq_children()),
            menu_item(30, separator=True),
            menu_item(40, 'Open Arctis Manager'),
            menu_item(41, 'Quit prototype'),
        ]
        return [0, {}, children]

    def refresh(self) -> None:
        self.revision += 1
        eq = self.app.summary.get('preset_index', 0)
        updated = [
            [item_id, {'toggle-state': Variant('i', 1 if index == eq else 0)}]
            for item_id, (index, _label) in EQ_ITEMS.items()
        ]
        self.ItemsPropertiesUpdated(updated, [])
        self.LayoutUpdated(self.revision, 20)
        self.LayoutUpdated(self.revision, 0)

    @dbus_property(access=PropertyAccess.READ)
    def Version(self) -> 'u': return 3
    @dbus_property(access=PropertyAccess.READ)
    def TextDirection(self) -> 's': return 'ltr'
    @dbus_property(access=PropertyAccess.READ)
    def Status(self) -> 's': return 'normal'
    @dbus_property(access=PropertyAccess.READ)
    def IconThemePath(self) -> 'as': return []

    @method()
    def GetLayout(self, parent_id: 'i', recursion_depth: 'i',
                  property_names: 'as') -> 'u(ia{sv}av)':
        return [self.revision, self.layout(parent_id)]

    @method()
    def GetGroupProperties(self, ids: 'ai', property_names: 'as') -> 'a(ia{sv})':
        return []

    @method()
    def GetProperty(self, item_id: 'i', name: 's') -> 'v':
        return Variant('s', '')

    @method()
    async def Event(self, item_id: 'i', event_id: 's', data: 'v', timestamp: 'u'):
        if event_id != 'clicked':
            return
        if item_id in EQ_ITEMS:
            await self.app.set_eq(EQ_ITEMS[item_id][0])
        elif item_id == 40:
            executable = shutil.which('lam-gui') or '/usr/local/bin/lam-gui'
            subprocess.Popen([executable], start_new_session=True)
        elif item_id == 41:
            self.app.stop.set()

    @method()
    async def EventGroup(self, events: 'a(isvu)') -> 'ai':
        for item_id, event_id, data, timestamp in events:
            await self.Event(item_id, event_id, data, timestamp)
        return []

    @method()
    def AboutToShow(self, item_id: 'i') -> 'b': return False
    @method()
    def AboutToShowGroup(self, ids: 'ai') -> 'aiai': return [[], []]

    @signal()
    def ItemsPropertiesUpdated(self, updated: list, removed: list) -> 'a(ia{sv})a(ias)':
        return [updated, removed]
    @signal()
    def LayoutUpdated(self, revision: int, parent: int) -> 'ui':
        return [revision, parent]
    @signal()
    def ItemActivationRequested(self, item_id: int, timestamp: int) -> 'iu':
        return [item_id, timestamp]


class StatusNotifier(ServiceInterface):
    def __init__(self, app: 'Prototype') -> None:
        super().__init__('org.kde.StatusNotifierItem')
        self.app = app

    @dbus_property(access=PropertyAccess.READ)
    def Category(self) -> 's': return 'Hardware'
    @dbus_property(access=PropertyAccess.READ)
    def Id(self) -> 's': return 'lam-native-prototype'
    @dbus_property(access=PropertyAccess.READ)
    def Title(self) -> 's': return 'Arctis Manager (native menu prototype)'
    @dbus_property(access=PropertyAccess.READ)
    def Status(self) -> 's': return 'Active'
    @dbus_property(access=PropertyAccess.READ)
    def WindowId(self) -> 'u': return 0
    @dbus_property(access=PropertyAccess.READ)
    def IconName(self) -> 's': return ''
    @dbus_property(access=PropertyAccess.READ)
    def IconPixmap(self) -> 'a(iiay)': return self.app.icon_data
    @dbus_property(access=PropertyAccess.READ)
    def OverlayIconName(self) -> 's': return ''
    @dbus_property(access=PropertyAccess.READ)
    def OverlayIconPixmap(self) -> 'a(iiay)': return []
    @dbus_property(access=PropertyAccess.READ)
    def AttentionIconName(self) -> 's': return ''
    @dbus_property(access=PropertyAccess.READ)
    def AttentionIconPixmap(self) -> 'a(iiay)': return []
    @dbus_property(access=PropertyAccess.READ)
    def AttentionMovieName(self) -> 's': return ''
    @dbus_property(access=PropertyAccess.READ)
    def ToolTip(self) -> '(sa(iiay)ss)': return ['', [], self.Title, 'Native menu prototype']
    @dbus_property(access=PropertyAccess.READ)
    def ItemIsMenu(self) -> 'b': return True
    @dbus_property(access=PropertyAccess.READ)
    def Menu(self) -> 'o': return '/StatusNotifierMenu'

    @method()
    def Activate(self, x: 'i', y: 'i'): pass
    @method()
    def ContextMenu(self, x: 'i', y: 'i'): pass
    @method()
    def SecondaryActivate(self, x: 'i', y: 'i'): pass
    @method()
    def Scroll(self, delta: 'i', orientation: 's'): pass


class Prototype:
    def __init__(self) -> None:
        self.stop = asyncio.Event()
        self.icon_data = _pixmap_to_sni(get_icon_pixmap())
        self.summary = {'device': 'Arctis Manager', 'battery': '—', 'mic': '—',
                        'preset': '—', 'preset_index': 0}
        self.bus = None
        self.menu = NativeMenu(self)

    async def call(self, path: str, iface: str, member: str, *args):
        intro = await self.bus.introspect(LAM_BUS, path)
        proxy = self.bus.get_proxy_object(LAM_BUS, path, intro).get_interface(iface)
        return await getattr(proxy, f'call_{member}')(*args)

    async def update(self) -> None:
        try:
            raw_status = json.loads(await self.call(STATUS_PATH, STATUS_IFACE, 'get_status'))
            raw_settings = json.loads(await self.call(SETTINGS_PATH, SETTINGS_IFACE, 'get_settings'))
            headset = raw_status.get('headset', {})
            mic = raw_status.get('mic', {})
            index = int(raw_settings.get('device', {}).get('eq_preset', 0))
            names = raw_settings.get('settings_config', {}).get('eq_preset', {}) \
                .get('values_mapping', {})
            battery = headset.get('headset_batt_level', {}).get('value')
            muted = mic.get('mic_muted', {}).get('value')
            self.summary.update({
                'device': 'Arctis Nova Pro Wireless',
                'battery': f'{battery}%' if battery is not None else '—',
                'mic': 'Muted' if muted else 'On',
                'preset_index': index,
                'preset': names.get(str(index), str(index)).replace('_', ' ').title(),
            })
        except Exception:
            self.summary.update({'device': 'No device / daemon offline', 'battery': '—',
                                 'mic': '—', 'preset': '—'})
        self.menu.refresh()

    async def set_eq(self, index: int) -> None:
        try:
            await self.call(SETTINGS_PATH, SETTINGS_IFACE, 'set_setting',
                            'eq_preset', str(index))
            await self.update()
        except Exception:
            pass

    async def run(self) -> None:
        self.bus = await MessageBus().connect()
        service = f'org.kde.StatusNotifierItem-{os.getpid()}-2'
        await self.bus.request_name(service)
        self.bus.export('/StatusNotifierItem', StatusNotifier(self))
        self.bus.export('/StatusNotifierMenu', self.menu)
        for watcher_name in ('org.kde.StatusNotifierWatcher',
                             'org.freedesktop.StatusNotifierWatcher'):
            try:
                intro = await self.bus.introspect(watcher_name, '/StatusNotifierWatcher')
                watcher = self.bus.get_proxy_object(watcher_name, '/StatusNotifierWatcher', intro)
                iface = watcher.get_interface(watcher_name)
                await iface.call_register_status_notifier_item(service)
                break
            except Exception:
                continue

        loop = asyncio.get_running_loop()
        for sig in (unix_signal.SIGINT, unix_signal.SIGTERM):
            loop.add_signal_handler(sig, self.stop.set)
        while not self.stop.is_set():
            await self.update()
            try:
                await asyncio.wait_for(self.stop.wait(), timeout=3)
            except asyncio.TimeoutError:
                pass
        self.bus.disconnect()


if __name__ == '__main__':
    qt_app = QApplication([])
    asyncio.run(Prototype().run())
