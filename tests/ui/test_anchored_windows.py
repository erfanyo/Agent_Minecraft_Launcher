from PySide6.QtWidgets import QWidget


def _inline_online_page(name):
    from launcher_app.extensions.qml_page import QmlPage, QmlPageBuilder
    return QmlPageBuilder(QmlPage(
        'import QtQuick\nRectangle { objectName: "%s"; '
        'signal roomStatus(bool active, string problem); '
        'property bool monitor_background: false }' % name))


def test_online_menu_groups_everything_except_primary_pages(qtbot, monkeypatch):
    from launcher_app.extensions.plugin_manager import CENTER_PAGES
    from launcher_app.ui.online_center import OnlineCenter
    pages = [('lan_bridge', 'terracotta', '陶瓦联机', _inline_online_page('terracotta')),
             ('lan_bridge', 'easytier', 'EasyTier', _inline_online_page('easytier')),
             ('third_party', 'example', 'Example', _inline_online_page('example'))]
    monkeypatch.setitem(CENTER_PAGES, 'online', pages)
    center = OnlineCenter()
    qtbot.addWidget(center)
    menu = center.shell.menu
    assert [r['label'] for r in menu.entries() if menu.item_visible(r['route'])][:2] == ['陶瓦联机', 'EasyTier']
    assert len([r for r in menu.entries() if menu.item_visible(r['route'])]) == 3
    assert menu.entries()[2]['hint']
    assert center.shell.switch_by_label('Example')
    assert menu.is_group_open('other_online')


def test_online_connection_survives_page_switch_and_reports_disconnect_once(qtbot, monkeypatch):
    from PySide6.QtTest import QSignalSpy
    from PySide6.QtWidgets import QStackedWidget
    from launcher_app.extensions.plugin_manager import CENTER_PAGES
    from launcher_app.extensions.qml_page import QmlPage, QmlPageBuilder
    from launcher_app.ui.online_center import OnlineCenter
    seen = []
    page = QmlPage(
        'import QtQuick\nRectangle { objectName: "onlineRoomQmlPage"; '
        'signal roomStatus(bool active, string problem); '
        'property bool monitor_background: false }',
        lambda root: seen.append(root))
    monkeypatch.setitem(CENTER_PAGES, 'online',
                        [('lan_bridge', 'terracotta', '陶瓦联机', QmlPageBuilder(page))])
    tabs = QStackedWidget()
    qtbot.addWidget(tabs)
    center = OnlineCenter()
    tabs.addWidget(center)
    tabs.addWidget(QWidget())
    room = seen[0]
    errors = QSignalSpy(center.disconnected)
    room.roomStatus.emit(True, '')
    tabs.setCurrentIndex(1)
    assert center.connected
    room.roomStatus.emit(False, 'disconnected')
    room.roomStatus.emit(False, 'disconnected')
    tabs.setCurrentIndex(0)
    assert seen[0] is room
    assert not center.connected and errors.count() == 1
