import pytest
from PySide6.QtWidgets import QWidget, QMessageBox

from launcher_app.ui.import_safety import check_before_import

pytestmark = pytest.mark.ui


@pytest.mark.parametrize('state,answer,expected', [
    ('attention_required', QMessageBox.StandardButton.Yes, False),
    ('unavailable', QMessageBox.StandardButton.No, False),
    ('unavailable', QMessageBox.StandardButton.Yes, True),
])
def test_preflight_gates_import(qtbot, monkeypatch, state, answer, expected):
    window = QWidget()
    qtbot.addWidget(window)
    calls, warnings, notices = [], [], []
    monkeypatch.setattr('launcher_app.resources.import_safety.prepare_import', lambda *a, **k: {
        'path': 'prepared.zip', 'original': 'original.zip', 'layers': [],
        'antivirus': {'status': state, 'message': 'scan result'}})
    monkeypatch.setattr('settings.load_settings', lambda: {'cloud_drive_defender_scan': False})
    monkeypatch.setattr('launcher_app.ui.optional_notices.antivirus_notice',
                        lambda *a: notices.append(True))
    monkeypatch.setattr('launcher_app.ui.import_safety.modal_question', lambda *a, **k: answer)
    monkeypatch.setattr('launcher_app.ui.import_safety.inline_warning',
                        lambda *a, **k: warnings.append(True))
    check_before_import(window, 'original.zip', calls.append)
    qtbot.waitUntil(lambda: not window._import_safety_task.is_running)
    qtbot.wait(30)
    assert bool(calls) == expected
    assert bool(warnings) == (state == 'attention_required')
    assert bool(notices) == (state != 'attention_required')


def test_classic_import_rejects_unrecognized_archive_before_confirmation(qtbot, monkeypatch):
    window = QWidget()
    qtbot.addWidget(window)
    calls, warnings, prompts = [], [], []
    monkeypatch.setattr('launcher_app.resources.import_safety.prepare_import', lambda *a, **k: {
        'path': 'prepared.zip', 'original': 'original.zip',
        'layers': [{'review': {'kind': 'unknown-archive'}}],
        'formatChecked': True, 'modpackFormat': None,
        'antivirus': {'status': 'not_requested', 'message': 'scan result'}})
    monkeypatch.setattr('settings.load_settings', lambda: {'cloud_drive_defender_scan': False})
    monkeypatch.setattr('launcher_app.ui.import_safety.inline_warning',
                        lambda *a, **k: warnings.append(a))
    monkeypatch.setattr('launcher_app.ui.import_safety.modal_question',
                        lambda *a, **k: prompts.append(a))
    check_before_import(window, 'original.zip', calls.append, require_modpack_format=True)
    qtbot.waitUntil(lambda: not window._import_safety_task.is_running)
    qtbot.wait(30)
    assert calls == []
    assert warnings and '不是可识别的整合包' in str(warnings[0])
    assert prompts == []


def test_import_confirmation_is_short(qtbot, monkeypatch):
    window = QWidget()
    qtbot.addWidget(window)
    seen = []
    window._prompt_import_review = lambda text, action: seen.append(text) or True
    monkeypatch.setattr('launcher_app.resources.import_safety.prepare_import', lambda *a, **k: {
        'path': 'prepared.zip', 'original': 'original.zip', 'layers': [{'review': {
            'warnings': ['结构与完整性检查不是杀毒扫描，不能证明代码无害；不会运行包内文件或自动导入。']}}],
        'formatChecked': True, 'modpackFormat': 'modrinth',
        'antivirus': {'status': 'no_detection_reported', 'message': 'scan result'}})
    monkeypatch.setattr('settings.load_settings', lambda: {'cloud_drive_defender_scan': False})
    monkeypatch.setattr('launcher_app.ui.optional_notices.antivirus_notice', lambda *a: None)
    check_before_import(window, 'original.zip', lambda path: None)
    qtbot.waitUntil(lambda: not window._import_safety_task.is_running)
    qtbot.wait(30)
    assert len(seen) == 1
    assert len(seen[0].splitlines()) <= 2
    assert '请确认整合包来源安全' in seen[0]
