"""Native Quick assistant preferences and settings-center save integration."""
from unittest.mock import patch

import pytest
from PySide6.QtCore import QObject, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QComboBox, QApplication, QLineEdit, QMessageBox

from launcher_app.ai.preferences_form import AISettingsForm

pytestmark = pytest.mark.ui


def choose(root, name, value):
    picker = root.findChild(QObject, name)
    rows = picker.property("model")
    index = next(i for i, row in enumerate(rows) if row["key"] == value)
    picker.setProperty("currentIndex", index)
    picker.activated.emit(index)


def test_preference_roundtrip_preserves_zero_and_connection_ownership(qtbot, request):
    settings = {
        "ai_source": "local", "ai_strategy": "local_first", "ai_permission": "readonly",
        "ai_response_style": "technical", "context_window": 32768, "ai_multimodal": True,
        "ai_in_game": "on", "ai_in_game_quota": 0, "ai_in_game_cool": 0,
        "ai_in_game_quota_exempt": "Steve,Alex", "ai_api_key": "must-not-be-rewritten",
    }
    form = AISettingsForm(settings)
    request.addfinalizer(form.deleteLater)
    root = form.rootObject()
    assert form.findChildren(QComboBox) == [] and form.findChildren(QLineEdit) == []
    assert root.property("quota") == 0 and root.property("cooldown") == 0
    assert form.values() == {
        "ai_strategy": "local_first", "ai_permission": "readonly", "ai_response_style": "technical",
        "ai_multimodal": True, "ai_in_game": "on",
        "ai_in_game_quota": 0, "ai_in_game_cool": 0, "ai_in_game_quota_exempt": "Steve,Alex",
        "ai_mod_translate": True, "ai_mod_translate_selection": {}, "ai_cloud_tool_log": True,
        "ai_run_log_auto_cleanup": True, "ai_run_log_retention_days": 30,
        "ai_run_log_max_mb": 100, "ai_web_allowed_domains": "bilibili.com,b23.tv",
    }

    changes = []
    form.changed.connect(lambda: changes.append(True))
    choose(root, "strategyPicker", "hybrid")
    assert root.property("strategy") == "hybrid" and changes
    assert root.findChild(QObject, "contextWindow") is None
    vision = root.findChild(QObject, "vision")
    vision.click()
    assert not form.values()["ai_multimodal"]
    exempt = root.findChild(QObject, "quotaExempt")
    exempt.setProperty("text", "  Owner  ")
    exempt.textEdited.emit()
    assert form.values()["ai_in_game_quota_exempt"] == "Owner"


def test_workspace_permission_confirmation(qtbot, request):
    form = AISettingsForm({"ai_permission": "readonly"})
    request.addfinalizer(form.deleteLater)
    root = form.rootObject()
    choose(root, "permissionPicker", "workspace_write")
    assert root.property("permissionConfirmPending") is True
    assert root.property("permissionConfirmMessage")
    assert form.values()["ai_permission"] == "readonly"
    QTest.qWait(50)
    root.findChild(QObject, "permissionConfirmCancel").clicked.emit()
    QTest.qWait(50)
    assert root.property("permissionConfirmPending") is False
    assert form.values()["ai_permission"] == "readonly"
    choose(root, "permissionPicker", "workspace_write")
    QTest.qWait(50)
    root.findChild(QObject, "permissionConfirmYes").clicked.emit()
    QTest.qWait(50)
    assert root.property("permissionConfirmPending") is False
    assert form.values()["ai_permission"] == "workspace_write"


def test_settings_center_quick_form_uses_existing_autosave(qtbot, request):
    from settings.center import SettingsCenter
    with patch.object(SettingsCenter, "_refresh_java_list"), \
         patch("launcher_app.extensions.plugin_manager.discover_plugins_meta", return_value={}):
        center = SettingsCenter({"ai_configured": True})
    request.addfinalizer(center.deleteLater)
    assert center.ai_form.rootObject().findChild(QObject, "strategyPicker") is not None
    assert center.ai_form.rootObject().findChild(QObject, "translationModel") is not None
    center.shell.switch_to(center.shell.stack.indexOf(center.ai_form))
    assert center.shell.stack.currentWidget() is center.ai_form
    assert not hasattr(center, "mod_translate_check")
    assert not hasattr(center, "run_log_retention")
    assert not hasattr(center, "web_domains")
    assert not hasattr(center, "cloud_drive_section")
    with patch.object(center, "apply") as apply:
        center.ai_form.changed.emit()
        assert center._settings_save_timer.isActive()
        center.flush_autosave()
        apply.assert_called_once_with(automatic=True)


def test_preference_layout_and_visual_artifacts(qtbot, request):
    form = AISettingsForm({"ai_configured": True, "ai_in_game": "on", "ai_in_game_quota": 0})
    request.addfinalizer(form.deleteLater)
    form.rootObject().setProperty("explainLimits", True)
    from pathlib import Path
    folder = Path(request.config.getoption("--ui-artifacts")) / "ai-preferences"
    folder.mkdir(parents=True, exist_ok=True)
    form.resize(680, 800)
    form.show()
    QTest.qWait(120)
    assert form.grab().save(str(folder / "wide.png"))
    form.resize(340, 640)
    QTest.qWait(120)
    root = form.rootObject()
    form.resize(340, form.sizeHint().height())
    QTest.qWait(120)
    assert root.property("contentWidth") <= form.width()
    assert form.sizeHint().height() >= root.property("contentHeight")
    assert form.grab().save(str(folder / "narrow.png"))


def test_translation_models_refresh_and_roundtrip(qtbot, request):
    configured = {"ai_model_providers": {}}
    with patch("launcher_app.ai.model_registry.RESOURCES", {}), \
         patch("launcher_app.ai.model_registry.is_downloaded", return_value=False):
        form = AISettingsForm({}, model_settings=lambda: configured)
        request.addfinalizer(form.deleteLater)
        root = form.rootObject()
        assert len(root.property("translationModels")) == 1
        configured["ai_model_providers"] = {
            "deepseek": {"base_url": "https://api.deepseek.com/v1",
                         "models": [{"id": "deepseek-chat", "name": "DeepSeek Chat"}]}}
        root.translationModelsRequested.emit()
        key = "api:deepseek:deepseek-chat"
        assert any(row["key"] == key for row in root.property("translationModels"))
        choose(root, "translationModel", key)
    assert form.values()["ai_mod_translate_selection"] == {
        "kind": "api", "provider": "deepseek", "model": "deepseek-chat"}


def test_quick_archive_scan_keeps_native_file_dialog_and_notice(qtbot, tmp_path, request):
    archive = tmp_path / "pack.zip"
    archive.write_bytes(b"zip")
    from launcher_app.ui.security_settings import SecuritySettingsForm
    form = SecuritySettingsForm({})
    request.addfinalizer(form.deleteLater)
    root = form.rootObject()
    result = {"message": "扫描完成", "report_path": str(tmp_path / "report.txt")}
    with patch("launcher_app.ui.security_settings.pick_file",
               return_value=str(archive)), \
         patch("launcher_app.resources.antivirus.scan_available_archive", return_value=result) as scan, \
         patch("launcher_app.ui.optional_notices.antivirus_notice") as notice:
        root.scanRequested.emit()
        qtbot.waitUntil(lambda: not root.property("scanRunning"), timeout=5000)
    scan.assert_called_once_with(str(archive))
    notice.assert_called_once_with(form, result)
    assert "扫描完成" in root.property("scanStatus")


def test_embedded_connection_model_menu_and_narrow_layout(qtbot, request):
    from pathlib import Path
    from launcher_app.ai.chat_view import ChatView
    from launcher_app.ai.assistant_ui import _ChatInput
    from launcher_app.ai.quick_settings import ConnectionForm

    view = ChatView()
    request.addfinalizer(lambda s=view: (s.close(), s.deleteLater(), QApplication.processEvents()))
    composer = _ChatInput(view)
    view.resize(300, 640)
    view.show()
    QTest.qWait(120)
    root = view.rootObject()
    form = root.findChild(QObject, "aiConnection")
    settings = {
        "ai_cloud_provider": "siliconflow",
        "ai_cloud_base_url": "https://api.siliconflow.cn/v1",
        "ai_cloud_model": "deepseek-ai/DeepSeek-V4-Flash",
        "ai_cloud_api_keys": {"siliconflow": "first-key", "deepseek": "second-key"},
    }
    controller = ConnectionForm(view, settings, form)
    root.setCurrentIndex(4)
    QTest.qWait(120)
    assert root.currentIndex() == 4 and form.isVisible()
    assert form.property("contentWidth") <= view.width()
    assert form.property("keyText") == "first-key"

    form.selectProvider.emit("deepseek")
    assert form.property("provider") == "deepseek"
    assert form.property("keyText") == "second-key"
    assert controller.values()["ai_cloud_provider"] == "deepseek"

    opened = []
    composer.modelSettingsClicked.connect(lambda: opened.append(True))
    composer.form.showChoices([], "", True)
    manage = composer.form.findChild(QObject, "manageModels")
    assert manage.property("visible")
    manage.click()
    assert opened == [True]

    root.setCurrentIndex(4)
    QTest.qWait(120)
    folder = Path(request.config.getoption("--ui-artifacts")) / "ai-preferences"
    folder.mkdir(parents=True, exist_ok=True)
    assert view.grab().save(str(folder / "embedded-connection-narrow.png"))
