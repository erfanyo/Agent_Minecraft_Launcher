"""Shared-scene server workspace controller; reuses ServerCenter's logic."""
from PySide6.QtCore import QObject, QTimer, Signal

from launcher_app.servers.server_center import ServerCenterController, server_workspace_labels
from launcher_app.servers.server_log_view import ServerLog


class _BusyAnchor:
    def setEnabled(self, _value):
        pass


class ServerWorkspaceQml(QObject, ServerCenterController):
    count_changed = Signal(int)
    selection_changed = Signal(object)
    running_changed = Signal(bool)
    repair_finished = Signal(object)
    repair_progress = Signal(object)
    details_requested = Signal()

    def __init__(self, host, root):
        super().__init__(host)
        self.host = host
        self.root = root
        self._attached_session = None
        self._log_path = None
        self._log_offset = 0
        self._last_running = False
        self._repair = None
        self._last_repair = None
        self.servers = []
        self._selected_index = -1
        self.import_btn = _BusyAnchor()

        self.list_form = root.findChild(QObject, "serverList")
        self.task_form = root.findChild(QObject, "serverTask")
        self.log = ServerLog(root.findChild(QObject, "serverLog"))
        self.command_form = root.findChild(QObject, "serverCommand")
        self.list_form.selectRow.connect(self._select_row)
        self.list_form.launchRow.connect(self.launch)
        self.list_form.action.connect(self._list_action)
        self.command_form.send.connect(self.send_command)

        self._session_timer = QTimer(self)
        self._session_timer.setInterval(600)
        self._session_timer.timeout.connect(self._poll_session)
        self._session_timer.start()

    def rootObject(self):
        return self.root

    def isVisible(self):
        return bool(self.root.property("visible"))

    @staticmethod
    def labels():
        return server_workspace_labels()
