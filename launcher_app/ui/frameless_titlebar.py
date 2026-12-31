"""Workspace title scene and native frameless window operations."""
import sys
from PySide6.QtCore import QObject, QPoint, QRect
from PySide6.QtGui import QAction
from launcher_app.core.i18n import t
from launcher_app.ui.workspace.quick_theme import theme


def _title_bar_properties(title):
    return {
            "caption": title, "mac": sys.platform == "darwin",
            "labels": {"reset": t("恢复默认窗口尺寸"), "minimize": t("最小化"),
                       "close": t("关闭"), "pin": t("窗口置顶"), "unpin": t("取消置顶")},
            "gameText": t("尚未启动游戏"), "serverText": t("尚未启动服务端"),
            "gameHint": t("启动实例后这里会显示运行中的游戏"),
            "serverHint": t("显示由 AMCL 托管的运行中服务端"),
            "combinedText": t("尚未启动实例"),
            "combinedHint": t("游戏：尚未启动\n服务端：尚未启动"),
        }


class TitleBarController:
    """Title-bar actions bound to an existing WorkspaceTitle.qml root."""

    def _activate(self, action):
        window = self._win
        if action == "move":
            handle = window.windowHandle()
            if handle and not window.isMaximized():
                handle.startSystemMove()
        elif action == "maximize":
            window.showNormal() if window.isMaximized() else window.showMaximized()
        elif action == "pin":
            from launcher_app.ui.anchored_window import set_window_pinned
            root = self.rootObject()
            checked = not root.property("pinned")
            if set_window_pinned(window, checked, keep_window_visible=True):
                root.setProperty("pinned", checked)
        elif action == "minimize":
            window.showMinimized()
        elif action == "close":
            window.close()
        elif action == "reset":
            window.reset_window_geometry()

    def _touch_move_started(self, position):
        if self._win.isMaximized():
            return
        self._touch_move_origin = position.toPoint() if hasattr(position, "toPoint") else QPoint(position)
        self._touch_move_geometry = QRect(self._win.geometry())

    def _touch_move_moved(self, position):
        origin = getattr(self, "_touch_move_origin", None)
        if origin is None:
            return
        point = position.toPoint() if hasattr(position, "toPoint") else QPoint(position)
        rect = QRect(self._touch_move_geometry)
        rect.translate(point - origin)
        self._win.setGeometry(rect)

    def _touch_move_finished(self):
        self._touch_move_origin = None
        self._touch_move_geometry = None

    def add_status_action(self, text):
        action = QAction(text, self)
        self._actions.append(action)
        action.changed.connect(self._refresh_actions)
        self._refresh_actions()
        return action

    def remove_status_action(self, action):
        self._actions.remove(action)
        self._refresh_actions()

    def _activate_status(self, index):
        if 0 <= index < len(self._actions):
            self._actions[index].trigger()

    def _refresh_actions(self):
        self.rootObject().setProperty("statusActions", [
            {"text": action.text(), "hint": action.toolTip()} for action in self._actions])

    def refresh_theme(self):
        self.rootObject().setProperty("colors", theme())

def _bind_title_bar(controller, root, window):
    controller._win = window
    controller._root = root
    controller._actions = []
    root.setProperty("height", 40)
    root.requested.connect(controller._activate)
    root.statusRequested.connect(controller._activate_status)
    root.touchMoveStarted.connect(controller._touch_move_started)
    root.touchMoveMoved.connect(controller._touch_move_moved)
    root.touchMoveFinished.connect(controller._touch_move_finished)
    controller._touch_move_origin = None
    controller._touch_move_geometry = None


class TitleBarScene(TitleBarController, QObject):
    def __init__(self, host, root, window=None):
        super().__init__(host)
        _bind_title_bar(self, root, window if window is not None else host)

    def rootObject(self):
        return self._root


# ===================== Merged from win_frameless.py =====================
"""
无边框窗口在 Windows 上的两个补丁(仅 win32 生效):
1. 任务栏点击最小化:给窗口补 WS_MINIMIZEBOX,并保证是"应用窗口"(WS_EX_APPWINDOW,
   去掉 WS_EX_TOOLWINDOW),这样任务栏点击图标能正常最小化。
2. 四边/四角拉伸:WM_NCHITTEST 边缘命中检测(返回 HTLEFT/HTRIGHT/HTTOP/HTBOTTOM/…),
   让无边框窗口四周都能拉拽缩放。
"""
import sys


def is_win() -> bool:
    return sys.platform == "win32"


def apply_win_styles(hwnd) -> None:
    """给无边框窗口补 WS_MINIMIZEBOX + 应用窗口样式(任务栏可点击最小化)。"""
    if not is_win():
        return
    import ctypes
    from ctypes import wintypes
    GWL_STYLE = -16
    GWL_EXSTYLE = -20
    WS_MINIMIZEBOX = 0x00020000
    WS_EX_APPWINDOW = 0x00040000
    WS_EX_TOOLWINDOW = 0x00000080
    GCLP_HBRBACKGROUND = -10
    user32 = ctypes.windll.user32
    style = user32.GetWindowLongPtrW(hwnd, GWL_STYLE)
    ex = user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
    style |= WS_MINIMIZEBOX
    ex &= ~WS_EX_TOOLWINDOW
    ex |= WS_EX_APPWINDOW
    user32.SetWindowLongPtrW(hwnd, GWL_STYLE, style)
    user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, ex)


def hit_test(hwnd, sx, sy) -> int:
    """WM_NCHITTEST:返回应命中的边缘/角(非边缘返回 1=HTCLIENT)。sx/sy 为屏幕坐标。"""
    import ctypes
    from ctypes import wintypes
    r = wintypes.RECT()
    ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(r))
    b = 12   # 边缘命中判定范围(越宽越好抓;太窄不好拖)
    x = sx - r.left
    y = sy - r.top
    w = r.right - r.left
    h = r.bottom - r.top
    left = x < b
    right = x > w - b
    top = y < (b if left or right else 4)
    bottom = y > h - b
    HTLEFT, HTRIGHT, HTTOP, HTBOTTOM = 10, 11, 12, 15
    HTTOPLEFT, HTTOPRIGHT, HTBOTTOMLEFT, HTBOTTOMRIGHT = 13, 14, 16, 17
    if top and left:
        return HTTOPLEFT
    if top and right:
        return HTTOPRIGHT
    if bottom and left:
        return HTBOTTOMLEFT
    if bottom and right:
        return HTBOTTOMRIGHT
    if left:
        return HTLEFT
    if right:
        return HTRIGHT
    if top:
        return HTTOP
    if bottom:
        return HTBOTTOM
    return 1


def __getattr__(name):
    # The QQuickWidget title bar is legacy; production TitleBarScene uses the shared root.
    # FramelessTitleBar is now a full-QML host: a QQuickView (QuickWindow) that
    # self-hosts WorkspaceTitle.qml, keeping the widget-style API for callers.
    if name != "FramelessTitleBar":
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_window import QuickWindow

    class FramelessTitleBar(TitleBarController, QuickWindow):
        def __init__(self, window, title="AMCL"):
            super().__init__("WorkspaceTitle.qml", _title_bar_properties(title), window)
            _bind_title_bar(self, self.rootObject(), window)
            self.setFixedHeight(40)
    globals()["FramelessTitleBar"] = FramelessTitleBar
    return FramelessTitleBar
