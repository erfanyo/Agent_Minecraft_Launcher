"""Layout and interaction tests for the modpack export tree and format selector."""
from PySide6.QtCore import QMetaObject, QObject
from PySide6.QtQml import QQmlProperty
from PySide6.QtTest import QTest

import pytest

from launcher_app.resources.export_modpack import PackExportDialog
from launcher_app.ui.workspace.quick_window import QuickWindow

pytestmark = pytest.mark.ui


def _walk_visual(item):
    yield item
    for child in item.childItems():
        yield from _walk_visual(child)


def _find_visual(item, object_name):
    return next((x for x in _walk_visual(item) if x.objectName() == object_name), None)


def test_pack_export_tree_dashed_lines_and_right_aligned_checkboxes(qtbot, tmp_path, request):
    source = tmp_path / "instance"
    (source / "config" / "sub").mkdir(parents=True)
    (source / "config" / "a.toml").write_text("a", encoding="utf-8")
    (source / "config" / "sub" / "b.json").write_text("{}", encoding="utf-8")
    (source / "saves" / "world").mkdir(parents=True)
    (source / "saves" / "world" / "level.dat").write_bytes(b"save")

    dialog = PackExportDialog("ui-tree", str(source), base="1.21.1", loader="fabric",
                              loader_version="0.16.5")
    request.addfinalizer(dialog._surface.deleteLater)
    dialog._surface.resize(760, 680)
    dialog.show()
    dialog._expand("config")
    dialog._expand("saves")

    def tree_ready():
        root = dialog.root
        labels = [it for it in _walk_visual(root)
                  if it.objectName() == "entryLabel" and it.property("text")]
        texts = {lbl.property("text") for lbl in labels}
        return {"config", "a.toml", "sub", "saves", "world"} <= texts

    qtbot.waitUntil(tree_ready, timeout=3000)
    root = dialog.root
    rows = [it for it in _walk_visual(root) if it.objectName() == "entryDelegate"]
    assert len(rows) >= 5

    checkbox_right_edges = set()
    for row in rows:
        label = _find_visual(row, "entryLabel")
        check = _find_visual(row, "entryCheckBox")
        arrow = _find_visual(row, "expandArrow")
        lines = _find_visual(row, "treeLineCanvas")
        assert label is not None and check is not None and arrow is not None and lines is not None
        # Checkbox sits in one shared right-hand column after the label.
        assert check.property("x") > label.property("x")
        checkbox_right_edges.add(round(check.property("x") + check.property("width"), 1))

    # Every row's checkbox is aligned to the exact same right-hand position.
    assert len(checkbox_right_edges) == 1

    angles_by_label = {}
    folders_by_label = {}
    for row in rows:
        label = _find_visual(row, "entryLabel")
        arrow = _find_visual(row, "expandArrow")
        angles_by_label[label.property("text")] = arrow.property("angle")
        folders_by_label[label.property("text")] = arrow.property("folder")

    # Expanded folders point their triangle down (90 deg), collapsed point right (0).
    assert folders_by_label["config"] is True
    assert angles_by_label["config"] == 90
    assert angles_by_label["saves"] == 90
    assert angles_by_label["sub"] == 0
    assert folders_by_label["a.toml"] is False


def test_pack_export_check_box_click_updates_selection(qtbot, tmp_path, request):
    source = tmp_path / "instance"
    (source / "mods").mkdir(parents=True)
    (source / "mods" / "mod_a.jar").write_bytes(b"jar")

    dialog = PackExportDialog("ui-check", str(source), base="1.21.1", loader="fabric")
    request.addfinalizer(dialog._surface.deleteLater)
    dialog._surface.resize(760, 680)
    dialog.show()

    def row_for(label_text):
        for row in _walk_visual(dialog.root):
            if row.objectName() == "entryDelegate":
                lbl = _find_visual(row, "entryLabel")
                if lbl is not None and lbl.property("text") == label_text:
                    return row
        return None

    qtbot.waitUntil(lambda: row_for("mods") is not None, timeout=3000)
    assert dialog.entries["mods"]["checked"] is True

    row = row_for("mods")
    check = _find_visual(row, "entryCheckBox")
    check.property("checked")
    QMetaObject.invokeMethod(check, "click")
    qtbot.waitUntil(lambda: dialog.entries["mods"]["checked"] is False, timeout=3000)

    row = row_for("mods")
    check = _find_visual(row, "entryCheckBox")
    QMetaObject.invokeMethod(check, "click")
    qtbot.waitUntil(lambda: dialog.entries["mods"]["checked"] is True, timeout=3000)


def test_pack_export_format_combo_shows_full_names(qtbot, request):
    surface = QuickWindow("PackExport.qml", {"serverMode": False})
    request.addfinalizer(surface.deleteLater)
    surface.resize(760, 680)
    surface.show()
    QTest.qWait(150)

    root = surface.rootObject()
    combo = root.findChild(QObject, "formatComboBox")
    assert combo is not None
    assert combo.property("width") >= 300

    popup = QQmlProperty.read(combo, "popup")
    QMetaObject.invokeMethod(popup, "open")
    QTest.qWait(300)
    assert popup.property("visible") is True

    content_list = QQmlProperty.read(popup, "contentItem")
    assert content_list is not None
    assert content_list.property("count") == 3
    assert popup.property("height") >= 130

    options = {"Modrinth .mrpack", "CurseForge .zip", "扁平 .zip"}
    delegates = [child for child in _walk_visual(content_list)
                 if child.objectName() == "formatOptionDelegate"]
    assert {d.property("text") for d in delegates} == options
    for d in delegates:
        assert d.property("height") >= 40
