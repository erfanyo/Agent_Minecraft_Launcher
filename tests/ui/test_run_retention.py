"""Run-log retention lives only in the complete Quick AI preferences form."""
from unittest.mock import patch

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QSpinBox

from launcher_app.ai.preferences_form import AISettingsForm


def test_settings_values_and_manual_cleanup(qtbot, tmp_path, request):
    form = AISettingsForm({})
    request.addfinalizer(form.deleteLater)
    root = form.rootObject()
    assert form.findChildren(QSpinBox) == []
    assert {key: form.values()[key] for key in (
        "ai_run_log_auto_cleanup", "ai_run_log_retention_days", "ai_run_log_max_mb")} == {
        "ai_run_log_auto_cleanup": True,
        "ai_run_log_retention_days": 30,
        "ai_run_log_max_mb": 100,
    }
    root.findChild(QObject, "autoCleanup").click()
    assert not form.values()["ai_run_log_auto_cleanup"]
    days = root.findChild(QObject, "retentionDays")
    days.setProperty("value", 7)
    days.valueModified.emit()
    capacity = root.findChild(QObject, "retentionMb")
    capacity.setProperty("value", 20)
    capacity.valueModified.emit()
    with patch("paths.data_dir", return_value=str(tmp_path)), \
         patch("launcher_app.ai.run_retention.cleanup_run_logs", return_value={
             "deleted": 2, "freed_bytes": 1024 * 1024, "remaining_bytes": 0,
             "over_limit": False, "failed": 0}) as clean:
        root.findChild(QObject, "cleanupRuns").click()
        qtbot.waitUntil(lambda: not root.property("cleanupRunning"), timeout=5000)
    assert "2 份" in root.property("cleanupStatus")
    assert clean.call_args.args[0]["ai_run_log_retention_days"] == 7
    assert form.values()["ai_run_log_max_mb"] == 20
