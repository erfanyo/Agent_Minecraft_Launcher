"""Browser setup UI is isolated from unit tests' Qt lifecycles."""
from unittest.mock import patch
from launcher_app.browser import browser_setup as setup


def test_one_click_ui_reports_completion_and_allows_retry(qtbot):
    from launcher_app.features import browser_assistant
    from launcher_app.ui.workspace.workspace_shell import WorkspaceShell
    from PySide6.QtCore import QObject
    builders = []
    api = type('API', (), {'register_settings_page': lambda self, fn: builders.append(fn)})()
    browser_assistant.register(api)

    def configure(status):
        status('正在检查…')
        return '配置完成'

    with patch.object(setup, 'ready', return_value=False), \
         patch.object(setup, 'configure', side_effect=configure) as install:
        page = builders[0]()
        shell = WorkspaceShell()
        from pytestqt.qtbot import _add_widget
        _add_widget(qtbot._request.node, shell)
        root = shell.create_page(page.component, page.properties)
        host = QObject()
        page.bind(root, host)
        shell.show()
        root.setupRequested.emit()
        qtbot.waitUntil(lambda: not root.property("busy"), timeout=5000)
        assert root.property("statusText") == '配置完成'
        install.assert_called_once()
