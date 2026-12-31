import os

from PySide6.QtCore import QObject
from PySide6.QtGui import QVector2D
from PySide6.QtWidgets import QWidget

import launcher_app.resources.mod_deps as md
from launcher_app.resources.mod_graph import open_mod_dependency_graph
from launcher_app.ui.instance_manager import InstanceManagerDialog


def sample_graph():
    graph = md.ModGraph()
    graph.add_node(md.ModNode('main', file='main.jar', name='Main Mod', version='1.0'))
    graph.add_node(md.ModNode('installed-addon', file='addon.jar', name='Installed Addon'))
    graph.ensure_missing('required-lib')
    graph.ensure_optional('optional-addon')
    graph.add_edge('main', 'required-lib', md.REQUIRED)
    graph.add_edge('main', 'installed-addon', md.OPTIONAL)
    graph.add_edge('main', 'optional-addon', md.OPTIONAL)
    return graph


def test_graph_lives_in_mod_page_and_return_reuse_preserve_state(qtbot, tmp_path, request):
    instance = tmp_path / 'versions' / 'demo'
    (instance / 'mods').mkdir(parents=True)
    (instance / 'mods' / 'main.jar').write_bytes(b'mod')
    manager = InstanceManagerDialog({'id': 'demo', 'base': '1.21.1', 'loader': 'fabric'}, str(tmp_path))
    request.addfinalizer(manager.deleteLater)
    resources = manager._build_mods_tab()
    request.addfinalizer(resources.deleteLater)
    resources.resize(900, 600)
    resources.show()

    dialog = open_mod_dependency_graph('demo', sample_graph(), str(instance), manager, resources=resources)
    assert not isinstance(dialog, QWidget)
    assert dialog.rootObject().window() is resources.quickWindow()
    assert dialog.property('instanceDirectory') == os.path.normcase(os.path.abspath(str(instance)))
    assert dialog.root.property('embedded')
    assert resources.root.property('graphVisible')
    assert not resources.root.findChild(QObject, 'resourceListPage').property('visible')
    assert not dialog.root.property('optional')
    assert 'optional-addon' not in dialog.visible

    dialog.root.setProperty('optional', True)
    dialog.root.setProperty('focusOnly', True)
    dialog.find('Installed Addon')
    assert dialog.focus == 'installed-addon'
    assert dialog.root.property('message').startswith('Installed Addon · installed-addon')
    canvas = dialog.findChild(QObject, 'modGraphCanvas')
    assert canvas is not None
    qtbot.waitUntil(lambda: canvas.property('zoom') > 0)
    pinch = dialog.findChild(QObject, 'modGraphPinch')
    assert pinch is not None
    before_zoom = canvas.property('zoom')
    pinch.scaleChanged.emit(1.25)
    assert canvas.property('zoom') == before_zoom * 1.25
    before_dx = canvas.property('dx')
    before_dy = canvas.property('dy')
    pinch.translationChanged.emit(QVector2D(12, -8))
    assert canvas.property('dx') == before_dx + 12
    assert canvas.property('dy') == before_dy - 8
    zoom = canvas.property('zoom')
    dx = canvas.property('dx')

    dialog.root.back.emit()
    assert not dialog.isVisible()
    assert resources.root.findChild(QObject, 'resourceListPage').property('visible')
    reopened = open_mod_dependency_graph(
        'demo', sample_graph(), str(instance), manager, resources=resources)
    assert reopened is dialog
    assert dialog.isVisible()
    assert dialog.root.property('optional')
    assert dialog.root.property('focusOnly')
    assert dialog.focus == 'installed-addon'
    assert canvas.property('zoom') == zoom
    assert canvas.property('dx') == dx
    assert len(manager._mod_dependency_graphs) == 1

    dialog.find('not-installed-anywhere')
    assert dialog.root.property('message') == '没找到：not-installed-anywhere'


def test_standalone_entry_reuses_window_and_close_releases_it(qtbot, tmp_path):
    parent = QWidget()
    qtbot.addWidget(parent)
    instance = tmp_path / 'standalone'

    dialog = open_mod_dependency_graph('demo', sample_graph(), str(instance), parent)
    assert dialog.isVisible()
    assert dialog.window().windowTitle() == 'Mod 依赖分析 — demo'
    assert open_mod_dependency_graph('demo', sample_graph(), str(instance), parent) is dialog

    destroyed = []
    dialog._surface.destroyed.connect(lambda: destroyed.append(True))
    dialog.close()
    qtbot.waitUntil(lambda: destroyed == [True])
    assert not parent._mod_dependency_graphs
