"""First-run controls, illustrations, path consent and optional credentials."""
from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import QObject, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from launcher_app.ui.onboarding import OnboardingDialog, PathAssessment


@pytest.fixture
def wizard():
    app = QApplication.instance() or QApplication([])
    with patch("launcher_app.ui.onboarding.load_settings", return_value={}):
        dialog = OnboardingDialog()
    dialog.show()
    app.processEvents()
    yield dialog
    dialog.close()
    dialog.deleteLater()


def test_illustrated_choices_and_keyboard(wizard):
    root = wizard.content
    novice, veteran = [root.findChild(QObject, key) for key in ("newbie", "veteran")]
    assert novice.parentItem() == veteran.parentItem()
    assert novice.x() != veteran.x()
    for item in (novice, veteran):
        image = item.findChild(QObject, "illustration")
        assert Path(image.property("source").toLocalFile()).is_file()
        assert image.property("paintedWidth") > 0 and image.property("paintedHeight") > 0
        assert item.property("caption")
    veteran.forceActiveFocus()
    QTest.keyClick(wizard, Qt.Key_Return)
    assert not root.property("newbie")


def test_optional_ai_and_previous_step(wizard, tmp_path):
    root = wizard.content
    root.advance.emit(False)
    root.setProperty("directory", str(tmp_path))
    root.setProperty("step", 0)
    root.advance.emit(False)
    assert root.property("directory") == str(tmp_path)
    with patch("launcher_app.ui.onboarding.assess_game_path", return_value=PathAssessment([], [])), patch("launcher_app.ui.onboarding.save_settings") as save, patch("paths.set_game_dir") as use:
        root.advance.emit(False)
        assert root.property("step") == 2
        assert "硅基流动" in root.property("guide")
        root.advance.emit(False)
        use.assert_called_once_with(str(tmp_path))
        assert "ai_api_key" not in save.call_args.args[0]
        assert wizard.want_tutorial


def test_path_requires_explicit_consent_and_edits_invalidate_it(wizard):
    root = wizard.content
    root.advance.emit(False)
    with patch("launcher_app.ui.onboarding.assess_game_path", return_value=PathAssessment([], ["warning"])):
        root.advance.emit(False)
        assert root.property("awaitingConfirmation")
        root.advance.emit(True)
        assert root.property("step") == 2
        root.setProperty("step", 1)
        root.setProperty("directory", "C:/changed")
        root.advance.emit(False)
        assert root.property("awaitingConfirmation")
    with patch("launcher_app.ui.onboarding.assess_game_path", return_value=PathAssessment(["error"], [])):
        root.advance.emit(True)
        assert root.property("step") == 1

def test_editing_connection_saves_only_on_finish(wizard, tmp_path):
    root = wizard.content
    root.advance.emit(False)
    root.setProperty("directory", str(tmp_path))
    with patch("launcher_app.ui.onboarding.assess_game_path", return_value=PathAssessment()), patch("launcher_app.ui.onboarding.save_settings") as save, patch("paths.set_game_dir"):
        root.advance.emit(False)
        form = root.findChild(QObject, "connectionForm")
        form.setProperty("keyText", "test-only")
        form.edited.emit()
        save.assert_not_called()
        root.advance.emit(False)
        assert save.call_args.args[0]["ai_cloud_api_key"] == "test-only"


def test_closing_before_finish_keeps_original_settings(wizard):
    with patch("launcher_app.ui.onboarding.save_settings") as save, patch("paths.set_game_dir") as use:
        wizard.content.advance.emit(False)
        wizard.close()
        assert not wizard.want_tutorial
        save.assert_not_called()
        use.assert_not_called()
