# -*- coding: utf-8 -*-
"""
下载指示器:窗口左下角(状态栏左端)的圆形 ⬇ 按钮 + 外圈环形进度条。
- 下载中:显示并实时画进度弧
- 点击:打开任务中心详情(本次下载的状态消息流 + 进度,见 task_center.py)
"""
from launcher_app.core.i18n import t
from PySide6.QtCore import QObject, QPoint, QRect, QSize, Qt, Signal, QTimer
from launcher_app.ui.ui_style import qt_color as _paint_color


class DownloadIndicatorScene(QObject):
    """Status-ball controller backed by the shared WorkspaceShell overlay."""

    clicked = Signal()
    shown = Signal()

    def __init__(self, shell, host=None):
        super().__init__(shell)
        self.shell = shell
        self.host = host if host is not None else shell
        root = shell.rootObject()
        self.ball = root.findChild(QObject, "statusBall")
        if self.ball is None:
            raise RuntimeError("WorkspaceShell.qml is missing statusBall")
        self._value = 0
        self._maximum = 1
        self._completed = False
        self._failed = False
        self._waiting = True
        self._active = False
        self._relative_position = None
        self._dragging = None
        self._task_summary = None
        self._persistent_failure = False
        self._visible = False
        self._tooltip = ""
        self.ball.clicked.connect(self.clicked.emit)
        self.ball.dragFinished.connect(self._on_drag_finished)
        self.ball.setProperty("visible", False)

    def _on_drag_finished(self, relative_x, relative_y):
        self._dragging = None
        self._relative_position = (float(relative_x), float(relative_y))

    def set_persistent_failure(self, value):
        self._persistent_failure = bool(value)
        self._sync_visual()

    def set_task_summary(self, active, waiting, failed=False):
        self._task_summary = (active, waiting, failed)
        self.setToolTip(t('AI 聊天') if not (active or waiting or failed) else t('{v0} 项进行中 · {v1} 项等待确认；点击查看任务与日志').format(v0=(active), v1=(waiting)))
        self._sync_visual()

    def set_progress(self, done: int, total: int):
        self._value = max(done, 0)
        self._maximum = max(total, 1)
        self._completed = False
        self._failed = False
        self._waiting = False
        self._sync_visual()

    def set_waiting(self):
        self._waiting = True
        self._completed = False
        self._failed = False
        self._sync_visual()

    def set_completed(self, completed: bool = True):
        self._completed = bool(completed)
        self._failed = False
        if completed:
            self._waiting = False
        self._sync_visual()

    def set_failed(self, failed=True):
        self._failed = bool(failed)
        if failed:
            self._completed = False
            self._waiting = False
        self._sync_visual()

    def set_active(self, active: bool):
        self._active = active
        self._sync_visual()

    def _sync_visual(self):
        active, confirmations, _ = self._task_summary or (0, 0, False)
        self.ball.setProperty("activeTasks", active)
        self.ball.setProperty("confirmations", confirmations)
        self.ball.setProperty("persistentFailure", self._persistent_failure)
        self.ball.setProperty("failed", self._failed)
        self.ball.setProperty("completed", self._completed)
        self.ball.setProperty("waiting", self._waiting)
        self.ball.setProperty("progress", max(0, min(1, self._value / max(1, self._maximum))))
        self.ball.setProperty("pressed", self._dragging is not None)

    def setToolTip(self, text):
        self._tooltip = str(text)
        self.ball.setProperty("tip", self._tooltip)

    def toolTip(self):
        return self._tooltip

    def show(self):
        self._visible = True
        self.ball.setProperty("visible", True)
        self.shown.emit()

    def hide(self):
        self._visible = False
        self.ball.setProperty("visible", False)

    def setVisible(self, visible):
        if visible:
            self.show()
        else:
            self.hide()

    def isVisible(self):
        return self._visible

    def raise_(self):
        pass

    def update(self):
        pass

    def parentWidget(self):
        return self.host

    def window(self):
        return self.host.window()

    def width(self):
        return 46

    def height(self):
        return 46

    def size(self):
        return QSize(46, 46)

    def geometry(self):
        return QRect(int(self.ball.property("x") or 0),
                     int(self.ball.property("y") or 0), 46, 46)

    def move(self, x, y):
        self.ball.setProperty("x", int(x))
        self.ball.setProperty("y", int(y))

    def mapToGlobal(self, point):
        return self.host.mapToGlobal(
            QPoint(int(self.ball.property("x") or 0) + point.x(),
                   int(self.ball.property("y") or 0) + point.y()))


def download_detail_labels():
    return {"progress": t("进度:"), "cancel": t("取消下载"), "retry": t("重试下载"),
            "retryHint": t("重新执行本次任务；已校验的文件会复用，不用全部重下")}


def bind_download_detail(page, log_lines, done, total, *, live=None, cancel=None,
                         retry=None, running=None, retryable=None):
    previous = []
    page.setProperty("hasCancel", cancel is not None)
    page.setProperty("hasRetry", retry is not None)
    if cancel:
        page.cancel.connect(cancel)
    if retry:
        page.retry.connect(retry)

    def update(lines, done, total):
        nonlocal previous
        lines = list(lines[-2000:])
        if previous != lines:
            if lines[:len(previous)] == previous:
                added = lines[len(previous):]
            else:
                page.clearLog()
                added = lines
            if added:
                page.appendLog("\n".join(added))
            previous = lines
        page.setProperty("done", done)
        page.setProperty("total", total)
        active = running() if running else True
        page.setProperty("canCancel", active)
        page.setProperty("canRetry", retryable() if retryable else not running or not active)

    update(log_lines, done, total)
    if live:
        timer = QTimer(page)
        timer.timeout.connect(lambda: update(*live()))
        timer.start(500)


def __getattr__(name):
    # The QQuickWidget indicator is legacy; production uses DownloadIndicatorScene.
    # DownloadIndicator is now a full-QML host: a QQuickView (QuickWindow) that
    # self-hosts StatusBall.qml, so the ball's drag/click live in QML and surface
    # here through the same widget-style API as before.
    if name != "DownloadIndicator":
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_window import QuickWindow

    class DownloadIndicator(QuickWindow):
        """可在主窗口内拖动的状态球（自托管 StatusBall.qml 的全 QML 版本）。"""

        clicked = Signal()
        shown = Signal()   # 显示时发出,主窗口据此把悬浮球摆到默认位置

        def __init__(self, parent=None):
            # 46x46 is applied both as root-item properties and as the view's fixed
            # size so the ball is sized before and after show() (offscreen).
            super().__init__("StatusBall.qml",
                             {"interactive": True, "width": 46, "height": 46}, parent)
            self._value = 0
            self._maximum = 1
            self._completed = False
            self._failed = False
            self._waiting = True
            self._relative_position = None
            self._dragging = None      # 悬浮球拖动偏移
            self._task_summary = None
            self._persistent_failure = False
            self.ball = self.rootObject()
            self.ball.clicked.connect(self.clicked.emit)
            self.ball.dragFinished.connect(self._on_drag_finished)
            self.setFixedSize(46, 46)
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.setToolTip(t('AI 聊天'))

        def _on_drag_finished(self, relative_x, relative_y):
            self._dragging = None
            self._relative_position = (float(relative_x), float(relative_y))

        def set_persistent_failure(self, value):
            self._persistent_failure = bool(value)
            self._sync_visual()

        def set_task_summary(self, active, waiting, failed=False):
            self._task_summary = (active, waiting, failed)
            self.setToolTip(t('AI 聊天') if not (active or waiting or failed) else t('{v0} 项进行中 · {v1} 项等待确认；点击查看任务与日志').format(v0=(active), v1=(waiting)))
            self._sync_visual()

        def set_progress(self, done: int, total: int):
            self._value = max(done, 0)
            self._maximum = max(total, 1)
            # 新任务一开始就恢复为下载箭头；完成态由调用方明确设置，避免
            # 某些任务的 1/1 初始进度被误判为“已经完成”。
            self._completed = False
            self._failed = False
            self._waiting = False
            self._sync_visual()

        def set_waiting(self):
            self._waiting = True
            self._completed = False
            self._failed = False
            self._sync_visual()

        def set_completed(self, completed: bool = True):
            """设置任务成功完成态：绿色勾替代下载箭头。"""
            self._completed = bool(completed)
            self._failed = False
            if completed:
                self._waiting = False
            self._sync_visual()

        def set_failed(self, failed=True):
            self._failed = bool(failed)
            if failed:
                self._completed = False
                self._waiting = False
            self._sync_visual()

        def set_active(self, active: bool):
            self._active = active
            self._sync_visual()

        def _sync_visual(self):
            active, confirmations, _ = self._task_summary or (0, 0, False)
            self.ball.setProperty("activeTasks", active)
            self.ball.setProperty("confirmations", confirmations)
            self.ball.setProperty("persistentFailure", self._persistent_failure)
            self.ball.setProperty("failed", self._failed)
            self.ball.setProperty("completed", self._completed)
            self.ball.setProperty("waiting", self._waiting)
            self.ball.setProperty("progress", max(0, min(1, self._value / max(1, self._maximum))))
            self.ball.setProperty("pressed", self._dragging is not None)

        def showEvent(self, e):
            super().showEvent(e)
            self.shown.emit()

        # ---- QML position: the ball's x/y within the view (as in DownloadIndicatorScene) ----
        def pos(self):
            return QPoint(int(self.ball.property("x") or 0),
                          int(self.ball.property("y") or 0))

        def geometry(self):
            return QRect(int(self.ball.property("x") or 0),
                         int(self.ball.property("y") or 0), 46, 46)

        def move(self, x, y):
            self.ball.setProperty("x", int(x))
            self.ball.setProperty("y", int(y))

    globals()["DownloadIndicator"] = DownloadIndicator
    return DownloadIndicator
