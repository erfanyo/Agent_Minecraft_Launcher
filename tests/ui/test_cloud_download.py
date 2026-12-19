from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PySide6.QtQuick import QQuickView
from PySide6.QtWidgets import QWidget

from launcher_app.resources.cloud_drive_errors import CloudDriveError
from launcher_app.ui.cloud_download import CloudDownloadDialog, extract_url

pytestmark = pytest.mark.ui


def listing(provider='quark', directory=False):
    return {'status': 'listed', 'provider': provider, 'session_id': 'session', 'page': 1,
            'folder_id': '0', 'has_more': False, 'items': [
                {'id': 'file1', 'name': 'client.zip', 'directory': directory,
                 'archive': not directory, 'size': 100}]}


def status(dialog):
    return dialog.content.property('statusText')


@pytest.fixture
def dialog(qtbot, monkeypatch):
    monkeypatch.setattr('launcher_app.ui.optional_notices.antivirus_notice', lambda *args: None)
    host = QWidget()
    qtbot.addWidget(host)
    dialog = CloudDownloadDialog(host)
    dialog.show()
    return dialog


def open_listing(dialog, qtbot, monkeypatch, directory=False):
    monkeypatch.setattr('launcher_app.resources.cloud_drives.browse',
                        lambda *args, **kwargs: listing(directory=directory))
    dialog.content.setProperty('shareUrl', 'https://pan.quark.cn/s/demo')
    dialog.open_share()
    qtbot.waitUntil(lambda: dialog.listing_valid and not dialog.busy())
    dialog.content.setProperty('selectedIndex', 0)


def test_logged_out_download_retains_selection_then_can_retry(dialog, qtbot, monkeypatch, tmp_path):
    open_listing(dialog, qtbot, monkeypatch)
    assert isinstance(dialog, QQuickView)

    def needs_login(*args):
        raise CloudDriveError('请先登录，原选择保留', 'login_required')

    monkeypatch.setattr('launcher_app.resources.cloud_drives.receive', needs_login)
    dialog.download_selected()
    qtbot.waitUntil(lambda: '请先登录' in status(dialog) and not dialog.busy())
    assert dialog.selected()['id'] == 'file1'
    assert dialog.content.property('canDownload')
    assert dialog.content.property('canConnect')
    assert dialog.original is None
    assert not dialog.content.property('canImport')
    original = tmp_path / 'client.zip'
    original.write_bytes(b'kept')
    monkeypatch.setattr('launcher_app.resources.cloud_drives.receive', lambda *args: {
        'status': 'downloaded', 'path': str(original), 'notice': '原包已保存',
        'review': {'kind': 'modpack-candidate', 'warnings': [],
                   'antivirus': {'status': 'not_requested'}}})
    dialog.download_selected()
    qtbot.waitUntil(lambda: dialog.original is not None and not dialog.busy())
    assert dialog.content.property('canImport')
    assert original.read_bytes() == b'kept'


def test_failed_new_share_cannot_download_old_listing(dialog, qtbot, monkeypatch):
    open_listing(dialog, qtbot, monkeypatch)

    def fail(*args, **kwargs):
        raise CloudDriveError('需要验证', 'captcha_required')

    monkeypatch.setattr('launcher_app.resources.cloud_drives.browse', fail)
    dialog.content.setProperty('shareUrl', 'https://pan.baidu.com/s/1new?pwd=demo')
    dialog.open_share()
    qtbot.waitUntil(lambda: '需要验证' in status(dialog) and not dialog.busy())
    assert not dialog.content.property('canDownload')
    assert not dialog.content.property('listingValid')
    assert dialog.provider == 'baidu'
    assert dialog.content.property('canConnect')
    assert dialog.content.property('canBrowser')


@pytest.mark.parametrize('status_value,kind,antivirus,enabled', [
    ('scan_rejected', 'modpack-candidate', '', False),
    ('downloaded', 'unknown-archive', '', False),
    ('downloaded', 'modpack-candidate', 'attention_required', False),
    ('downloaded', 'server-candidate', 'not_requested', True)])
def test_import_handoff_requires_recognized_checked_archive(dialog, status_value, kind, antivirus, enabled):
    dialog.show_received({'status': status_value, 'path': 'C:/kept/archive.zip',
        'review': {'kind': kind, 'warnings': [], 'antivirus': {'status': antivirus}}})
    assert dialog.content.property('canImport') == enabled
    assert dialog.content.property('canOpenOriginal')


def test_directory_row_preserves_navigation_history(dialog, qtbot, monkeypatch):
    def browse(*args, **kwargs):
        if kwargs.get('folder_id') == 'file1':
            return dict(listing(), folder_id='file1')
        return listing(directory=True)

    monkeypatch.setattr('launcher_app.resources.cloud_drives.browse', browse)
    dialog.content.setProperty('shareUrl', 'https://pan.quark.cn/s/demo')
    dialog.open_share()
    qtbot.waitUntil(lambda: dialog.listing_valid and not dialog.busy())
    dialog.enter_row(0)
    qtbot.waitUntil(lambda: dialog.location[0] == 'file1' and not dialog.busy())
    assert dialog.history == [('0', '分享根目录')]
    assert dialog.content.property('canBack')
    dialog.go_back()
    qtbot.waitUntil(lambda: dialog.location[0] == '0' and not dialog.busy())
    assert dialog.history == []


def test_pasted_share_text_does_not_require_clean_url():
    assert extract_url('分享链接：https://pan.baidu.com/s/1abc?pwd=nova 提取码nova') == \
        'https://pan.baidu.com/s/1abc?pwd=nova'


def test_login_handoff_uses_current_provider(dialog, monkeypatch):
    dialog.provider = 'baidu'
    connect = Mock()
    monkeypatch.setattr('launcher_app.ui.cloud_drive_settings.credentials_dialog', connect)
    dialog.login()
    connect.assert_called_once_with(dialog.host, 'baidu')
    assert '不会自动授权' in status(dialog)


def test_close_cancels_request_and_reopened_dialog_can_close(dialog):
    task = SimpleNamespace(is_running=True, cancel=Mock())
    dialog.task = task
    dialog.reject()
    task.cancel.assert_called_once_with()
    assert not dialog.isVisible()
    dialog.task = None
    dialog.show()
    assert dialog.isVisible()
    dialog.reject()
    assert not dialog.isVisible()
