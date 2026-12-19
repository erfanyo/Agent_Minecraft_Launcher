from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication, QHBoxLayout, QListWidget, QPushButton, QVBoxLayout, QWidget
from launcher_app.ui.keyboard_nav import install_global_nav
from launcher_app.ui.workspace.quick_surface import QuickSurface


def test_quickview_arrow_keys_move_between_qml_targets(qtbot):
    from PySide6.QtCore import QObject
    from pytestqt.qtbot import _add_widget
    from launcher_app.ui.keyboard_nav import install_global_nav
    from launcher_app.ui.workspace.workspace_shell import WorkspaceShell

    shell = WorkspaceShell()
    _add_widget(qtbot._request.node, shell)
    shell.resize(500, 240)
    shell.show()
    qtbot.wait(50)
    shell._test_nav = install_global_nav(shell)
    item = shell.create_inline_page(
        'import QtQuick\nRectangle { width: 500; height: 240; '
        'Rectangle { objectName: "arrowA"; x: 10; y: 30; width: 100; height: 60; '
        'property bool arrowTarget: true; focus: true; color: "red" } '
        'Rectangle { objectName: "arrowB"; x: 240; y: 30; width: 100; height: 60; '
        'property bool arrowTarget: true; color: "blue" } }')
    assert item is not None
    shell.show_page(item)
    qtbot.wait(20)
    a = item.findChild(QObject, 'arrowA')
    b = item.findChild(QObject, 'arrowB')
    a.forceActiveFocus()
    qtbot.wait(20)
    assert shell.activeFocusItem() is a
    qtbot.keyClick(shell, Qt.Key_Right)
    qtbot.wait(20)
    assert shell.activeFocusItem() is b


def test_quickview_arrow_keys_select_resource_results(qtbot):
    from pytestqt.qtbot import _add_widget
    from launcher_app.ui.keyboard_nav import install_global_nav
    from launcher_app.ui.resource_results import ResourceResultsModel
    from launcher_app.ui.workspace.quick_theme import theme
    from launcher_app.ui.workspace.quick_window import QuickWindowSurface

    model = ResourceResultsModel()
    for i in range(3):
        model.append(f'row {i}', {'source': 'modrinth'})
    view = QuickWindowSurface('ResourceResults.qml', dict(
        entries=model.rows, colors=theme(), showBackdrop=False))
    _add_widget(qtbot._request.node, view)
    view.resize(420, 320)
    view.show()
    qtbot.wait(50)
    form = view.rootObject()
    model.bind_form(form)
    view._test_nav = install_global_nav(view)
    form.forceActiveFocus()
    qtbot.wait(20)
    assert view.activeFocusItem() is form
    qtbot.keyClick(view, Qt.Key_Down)
    assert model.currentRow() == 0
    qtbot.keyClick(view, Qt.Key_Down)
    assert model.currentRow() == 1
    qtbot.keyClick(view, Qt.Key_Up)
    assert model.currentRow() == 0


def test_resource_search_and_filters_are_arrow_targets(qtbot):
    from pytestqt.qtbot import _add_widget
    from launcher_app.ui.keyboard_nav import quick_targets
    from launcher_app.ui.workspace.quick_theme import theme
    from launcher_app.ui.workspace.quick_window import QuickWindowSurface

    search = QuickWindowSurface('ResourceSearch.qml', {
        'colors': theme(), 'hint': 'Search mods', 'caption': 'Search'})
    _add_widget(qtbot._request.node, search)
    search.resize(700, 46)
    search.show()
    qtbot.wait(30)
    targets = list(quick_targets(search))
    field = next(item for item, _ in targets if item.property('placeholderText') == 'Search mods')
    search._test_nav = install_global_nav(search)
    field.setProperty('text', 'abc')
    field.setProperty('cursorPosition', 3)
    field.forceActiveFocus()
    qtbot.wait(10)
    qtbot.keyClick(search, Qt.Key_Left)
    assert search.activeFocusItem() is field
    assert field.property('cursorPosition') == 2
    qtbot.keyClick(search, Qt.Key_Right)
    assert field.property('cursorPosition') == 3

    ordering = QuickWindowSurface('ResourceOrdering.qml', {
        'colors': theme(), 'showBackdrop': False,
        'labels': {'source': 'Source', 'sort': 'Sort', 'clear': 'Clear'},
        'sources': [{'label': 'All', 'key': 'all'}],
        'orders': [{'label': 'Popular', 'key': 'downloads'}],
    })
    _add_widget(qtbot._request.node, ordering)
    ordering.resize(700, 46)
    ordering.show()
    qtbot.wait(30)
    pickers = [item for item, _ in quick_targets(ordering)
               if item.property('arrowPopupOpen') is not None]
    assert len(pickers) == 2
    ordering._test_nav = install_global_nav(ordering)
    pickers[0].forceActiveFocus()
    qtbot.wait(10)
    assert ordering.activeFocusItem() is pickers[0]
    qtbot.keyClick(ordering, Qt.Key_Space)
    qtbot.wait(20)
    assert pickers[0].property('arrowPopupOpen')


def test_quickview_arrow_keys_select_instance_mod_cards(qtbot):
    from pytestqt.qtbot import _add_widget
    from launcher_app.ui.keyboard_nav import quick_targets
    from launcher_app.ui.workspace.quick_theme import theme
    from launcher_app.ui.workspace.quick_window import QuickWindowSurface

    rows = [{'file': f'{name}.jar', 'title': name, 'detail': 'example',
             'editable': True, 'disabled': False}
            for name in ('first', 'second', 'third')]
    view = QuickWindowSurface('InstanceResources.qml', {
        'colors': theme(), 'labels': {}, 'kind': 'mods', 'rows': rows})
    _add_widget(qtbot._request.node, view)
    view.resize(600, 420)
    view.show()
    qtbot.wait(50)
    root = view.rootObject()
    list_view = next(item for item, _ in quick_targets(view)
                     if item.metaObject().className().startswith('QQuickListView'))
    view._test_nav = install_global_nav(view)
    list_view.forceActiveFocus()
    qtbot.wait(10)
    def selected():
        value = root.property('selected')
        return value.toVariant() if hasattr(value, 'toVariant') else list(value)
    qtbot.keyClick(view, Qt.Key_Down)
    assert list_view.property('currentIndex') == 0
    assert selected() == ['first.jar']
    qtbot.keyClick(view, Qt.Key_Down)
    assert selected() == ['second.jar']
    qtbot.keyClick(view, Qt.Key_Up)
    assert selected() == ['first.jar']
