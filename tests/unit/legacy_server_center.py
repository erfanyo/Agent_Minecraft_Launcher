"""Test-only legacy QWidget ServerCenter shell moved out of production code."""
from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout

from launcher_app.core.i18n import t
from launcher_app.servers.server_center import ServerCenterController, server_workspace_labels


class ServerCenter(ServerCenterController, QWidget):
    count_changed = Signal(int)
    selection_changed = Signal(object)
    running_changed = Signal(bool)
    repair_finished = Signal(object)
    repair_progress = Signal(object)
    details_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._attached_session = None
        self._log_path = None
        self._log_offset = 0
        self._last_running = False
        self._repair = None
        self._last_repair = None
        layout = QVBoxLayout(self)
        from launcher_app.ui.workspace.quick_surface import QuickSurface
        from launcher_app.ui.workspace.home_action import HomeAction
        # Kept as a public busy-state anchor for background tasks. The visible
        # action lives in VersionHome's left command panel.
        self.import_btn = HomeAction(t('导入服务端压缩包'))
        self.import_btn.setParent(self)
        self.import_btn.clicked.connect(self.choose_import)
        self.import_btn.hide()
        self.servers = []
        self._selected_index = -1
        from launcher_app.servers.server_log_view import ServerLog
        workspace = QuickSurface('ServerWorkspace.qml', dict(labels=server_workspace_labels()))
        layout.addWidget(workspace, 1)
        root = workspace.rootObject()
        self.list_form = root.findChild(QObject, 'serverList')
        self.list_form.selectRow.connect(self._select_row)
        self.list_form.launchRow.connect(self.launch)
        self.list_form.action.connect(self._list_action)
        self.task_form = root.findChild(QObject, 'serverTask')
        self.log = ServerLog(root.findChild(QObject, 'serverLog'))
        self.command_form = root.findChild(QObject, 'serverCommand')
        self.command_form.send.connect(self.send_command)
        self._session_timer = QTimer(self)
        self._session_timer.setInterval(600)
        self._session_timer.timeout.connect(self._poll_session)
        self._session_timer.start()
