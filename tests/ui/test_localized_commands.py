import copy
from pathlib import Path

import pytest
from PySide6.QtCore import QObject
from launcher_app.core import i18n
from launcher_app.ui.instance_manager import InstanceManagerDialog

pytestmark = pytest.mark.ui


@pytest.mark.parametrize('language', ['en', 'ja', 'ar'])
def test_translated_labels_keep_original_command_identity(qtbot, monkeypatch, tmp_path, language):
    for key in ('_current', '_lang_pack_id', '_lang_pack', 'PACK_DIR', '_PACKS'):
        monkeypatch.setattr(i18n, key, copy.deepcopy(getattr(i18n, key)))
    i18n.load_packs_from_dir(str(Path(__file__).resolve().parents[2] / 'languages'))
    i18n.set_language(language)
    view = InstanceManagerDialog()
    qtbot.addWidget(view)
    view.inst_dir = str(tmp_path)
    view.inst_id = 'Preview'
    view._inst_base = '1.20.1'
    panel = view._build_command_tab()
    qtbot.addWidget(panel)
    from launcher_app.ui.workspace.quick_surface import QuickSurface
    from launcher_app.ai.command_templates import BUCKET_TEMPLATES, version_bucket
    root = panel.rootObject()
    category = root.findChild(QObject, "category")
    template = root.findChild(QObject, "templates")
    preview = root.findChild(QObject, "commandPreview")
    assert category.property("currentText") == i18n.t("天气/时间")
    assert template.property("currentText") == i18n.t(BUCKET_TEMPLATES[version_bucket("1.20.1")]["天气/时间"][0][0])
    assert preview.property("text") == "weather rain"
    category.setProperty("currentIndex", 1)
    assert template.property("currentIndex") == 0
    assert preview.property("text") and preview.property("text") != "weather rain"

def test_custom_commands_are_bound_to_each_instance(qtbot, tmp_path):
    import json
    view = InstanceManagerDialog()
    qtbot.addWidget(view)
    pages = []
    for name in ("first", "second"):
        view.set_instance({"id": name, "base": "1.20.1"}, str(tmp_path))
        view.shell.switch_by_label(i18n.t("指令库"))
        root = view.shell.stack.currentWidget().rootObject()
        root.add.emit(name, "say hello\nsay again")
        pages.append(tmp_path / "versions" / name / ".bridge/custom_commands.json")
    root.remove.emit(0, "first", "say hello\nsay again")
    assert json.loads(pages[1].read_text())["commands"][0]["name"] == "second"
    root.remove.emit(0, "second", "say hello\nsay again")
    assert json.loads(pages[1].read_text())["commands"] == []
    assert json.loads(pages[0].read_text())["commands"][0]["name"] == "first"
