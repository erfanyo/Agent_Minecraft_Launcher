"""EasyTier controls and background status updates shared by both launcher entry points."""
import ipaddress
import secrets
import string
import threading

from PySide6.QtCore import QObject, QTimer, Signal, Slot
from PySide6.QtGui import QGuiApplication
from launcher_app.ui.file_picker import pick_file

from launcher_app.core.i18n import t
from launcher_app.features import lan_bridge as lan


def easytier_properties() -> dict:
    """Initial properties for EasyTier.qml (shared by shared scene and wrapper)."""
    labels = {key: t(text) for key, text in {
        "title": "EasyTier 虚拟局域网",
        "info": "启动房间时会自动准备 EasyTier。启动/停止时可能弹出 UAC 授权，停止只影响本功能启动的进程。",
        "compatibility": "朋友不用换启动器：支持与使用 EasyTier 的其他启动器、独立 EasyTier 客户端联机。双方使用相同的网络名称（这里的房间名）和密钥，并确保 EasyTier 版本、网络配置兼容且节点可达。组网后，在 Minecraft 中连接房主的虚拟 IP 和游戏端口；游戏版本及 Mod 也要匹配。",
        "choose": "选择程序", "download": "自动下载 EasyTier",
        "path": "easytier-core.exe 路径（留空则自动检测）",
        "start": "启动房间", "stop": "停止房间", "empty": "启动房间后显示",
        "room": "房间名：", "secret": "密钥：", "ip": "虚拟 IP：", "copy": "复制",
        "copied": "已复制到剪贴板", "share": "一键复制房间信息",
        "shareHint": "复制房间名和密钥，请只分享给要一起联机的朋友。",
        "devices": "网络中的设备", "refresh": "立即刷新",
        "deviceHint": "每 5 秒自动刷新。这是 EasyTier 网络设备，不是 Minecraft 在线玩家。",
    }.items()}
    labels["columns"] = ["设备名", "虚拟 IP", "连接方式", "延迟（ms）"]
    return {"labels": labels}


class EasyTierController(QObject):
    """Embedded EasyTier controller for an existing EasyTier.qml root.

    ``host`` is the QWidget used for native file dialogs and visibility checks
    (the standalone wrapper itself, or the OnlineCenter page host).
    """

    roomStatus = Signal(bool, str)
    completed = Signal(str, object)
    progress = Signal(str)
    monitor_background = False

    def __init__(self, api, scene, host, parent=None):
        super().__init__(parent if parent is not None else scene)
        self.api = api
        self.page = scene
        self.host = host
        self.pending_start = False
        self.polling = False
        self.seen_install = None
        self.page.actionRequested.connect(self.handle_action)
        self.page.copyRequested.connect(self.copy_value)
        self.completed.connect(self.finish)
        self.progress.connect(self.set_status)
        self.poll_timer = QTimer(self, interval=5000)
        self.poll_timer.timeout.connect(self.poll)
        self.poll_timer.start()
        self.install_timer = QTimer(self, interval=2000)
        self.install_timer.timeout.connect(self.refresh_install)
        self.install_timer.start()
        QTimer.singleShot(0, self.refresh_install)
        self.clear_room()

    def rootObject(self):
        return self.page

    def isVisible(self):
        if self.host is None:
            return bool(self.page.property("visible"))
        host_visible = True
        if hasattr(self.host, "isVisible"):
            host_visible = bool(self.host.isVisible())
        return bool(host_visible and self.page.property("visible"))

    @Slot(str)
    def copy_value(self, value):
        QGuiApplication.clipboard().setText(value)

    @Slot(str)
    def set_status(self, message):
        self.page.setProperty("statusText", message)

    def clear_room(self):
        for key in ("roomName", "roomSecret", "virtualIp"):
            self.page.setProperty(key, "")
        self.page.setProperty("ipValid", False)
        self.page.setProperty("devices", [])
        self.page.setProperty("ipStatus", t("尚未启动房间"))
        self.page.setProperty("peerStatus", t("尚未启动房间"))

    def refresh_install(self):
        state = lan._configured_core, lan._install_state["easytier"]
        if self.seen_install == state or self.page.property("busy"):
            return
        if self.seen_install is not None and (not self.isVisible() or lan._session):
            return
        self.seen_install = state
        self.page.setProperty("corePath", state[0])
        current = lan.easytier_status()
        self.page.setProperty("recovery", not current["installed"] and bool(state[1]))
        if current["installed"]:
            self.set_status(t("EasyTier: ✅ 已找到 {v0}").format(v0=current["path"])
                            + (t("（运行中）") if current["running"] else ""))
        else:
            self.set_status(state[1] or t("EasyTier: ❌ 未找到；可重试下载或手动选择程序"))

    def run(self, action, work):
        def worker():
            try:
                result = work()
            except Exception as exc:
                result = {"error": str(exc)}
            try:
                self.completed.emit(action, result)
            except RuntimeError:
                pass  # Window closed while work was finishing.
        threading.Thread(target=worker, daemon=True).start()

    @Slot(str)
    def handle_action(self, action):
        if action == "refresh":
            self.poll()
            return
        if action not in ("choose", "download", "start", "stop") or self.page.property("busy"):
            return
        if action == "choose":
            path = pick_file(self.host, t("选择 easytier-core"), lan._configured_core,
                             t("程序 (*.exe);;所有文件 (*)"))
            if path:
                self.save_path(path)
                self.refresh_install()
            return
        if action == "start" and not lan._find_core():
            self.pending_start = True
            action = "download"
        self.page.setProperty("busy", True)
        if action == "download":
            self.set_status(t("正在自动准备 EasyTier…"))
            dest = self.api.data_path("easytier")
            self.run(action, lambda: {"path": lan.download_core(dest, self.progress.emit)})
        elif action == "start":
            room = "AMCL-" + "".join(secrets.choice(string.ascii_lowercase) for _ in range(5))
            secret = secrets.token_hex(10)
            self.run(action, lambda: dict(lan.setup_easytier(room, secret), room=room, secret=secret))
        elif action == "stop":
            self.run(action, lambda: {"ok": lan.stop_easytier()})

    def save_path(self, path):
        lan._configured_core = path
        self.api.set_config("easytier_core", path)
        self.page.setProperty("corePath", path)

    @Slot(str, object)
    def finish(self, action, result):
        if action == "poll":
            self.polling = False
            self.page.setProperty("refreshing", False)
            if not lan._session or result.get("token") != lan._session["token"]:
                return
            ip = result.get("ip") or ""
            try:
                ipaddress.ip_address(ip)
                valid = True
            except ValueError:
                valid = False
            self.page.setProperty("virtualIp", ip)
            self.page.setProperty("ipValid", valid)
            self.page.setProperty("ipStatus", result["message"])
            network = result.get("network", {})
            self.page.setProperty("devices", [list(row) for row in network.get("devices", [])])
            self.page.setProperty("peerStatus", network.get("message", "设备列表读取失败"))
            connected = network.get("connected")
            self.roomStatus.emit(connected is True, t("EasyTier 已断开连接。") if connected is False else "")
            return
        self.page.setProperty("busy", False)
        if action == "download":
            resume, self.pending_start = self.pending_start, False
            if not result.get("path"):
                self.set_status(t("下载失败：") + result.get("error", "") + t("\n可以重试；若 GitHub 连不上，换个网络或手动选择程序。"))
                self.page.setProperty("recovery", True)
                return
            self.save_path(result["path"])
            self.page.setProperty("recovery", False)
            self.set_status(t("下载完成，SHA-256 校验通过；程序路径已保存。点击“启动房间”才会联机。"))
            if resume:
                self.handle_action("start")
        elif action == "start" and result.get("ok"):
            self.page.setProperty("roomName", result["room"])
            self.page.setProperty("roomSecret", result["secret"])
            self.set_status(t("✅ 本机进程已启动，正在查询虚拟 IP；这不代表已与好友连通。"))
            self.poll()
        elif action == "stop" and result.get("ok"):
            self.clear_room()
            self.roomStatus.emit(False, "")
            self.set_status(t("已停止本功能启动的 EasyTier 房间。"))
        else:
            self.set_status(result.get("error") or t("❌ 未能停止 EasyTier；请在 UAC 弹窗中允许操作后重试。"))

    def poll(self):
        session = lan._session
        if self.polling or not (self.isVisible() or self.monitor_background and session):
            return
        if not session:
            self.clear_room()
            self.roomStatus.emit(False, "")
            return
        self.polling = True
        self.page.setProperty("refreshing", True)
        self.page.setProperty("peerStatus", t("正在刷新…"))
        def read():
            try:
                return dict(lan.read_virtual_ip(session), network=lan.read_network_devices(session))
            except Exception:
                return {"token": session["token"], "message": "本机状态读取失败"}
        self.run("poll", read)




def __getattr__(name):
    if name != 'EasyTierPage':
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_surface import QuickSurface

    class EasyTierPage(QuickSurface):
        """Standalone QuickSurface wrapper; keeps the legacy widget page API."""

        roomStatus = Signal(bool, str)
        completed = Signal(str, object)
        progress = Signal(str)

        def __init__(self, api):
            super().__init__("EasyTier.qml", easytier_properties())
            self.setObjectName("easyTierSettingsPage")
            self.setProperty("ai_pin_sensitive", True)
            self.api = api
            self.page = self.rootObject()
            self._controller = EasyTierController(api, self.page, self, parent=self)
            self._controller.roomStatus.connect(self.roomStatus)
            self._controller.completed.connect(self.completed)
            self._controller.progress.connect(self.progress)

        @property
        def monitor_background(self):
            return self._controller.monitor_background

        @monitor_background.setter
        def monitor_background(self, value):
            self._controller.monitor_background = value

        @property
        def pending_start(self):
            return self._controller.pending_start

        @pending_start.setter
        def pending_start(self, value):
            self._controller.pending_start = value

        @property
        def polling(self):
            return self._controller.polling

        @polling.setter
        def polling(self, value):
            self._controller.polling = value

        @property
        def seen_install(self):
            return self._controller.seen_install

        @seen_install.setter
        def seen_install(self, value):
            self._controller.seen_install = value

        @property
        def poll_timer(self):
            return self._controller.poll_timer

        @poll_timer.setter
        def poll_timer(self, value):
            self._controller.poll_timer = value

        @property
        def install_timer(self):
            return self._controller.install_timer

        @install_timer.setter
        def install_timer(self, value):
            self._controller.install_timer = value

        def copy_value(self, value):
            return self._controller.copy_value(value)

        def set_status(self, message):
            return self._controller.set_status(message)

        def clear_room(self):
            return self._controller.clear_room()

        def refresh_install(self):
            return self._controller.refresh_install()

        def run(self, action, work):
            return self._controller.run(action, work)

        def handle_action(self, action):
            return self._controller.handle_action(action)

        def save_path(self, path):
            return self._controller.save_path(path)

        def finish(self, action, result):
            return self._controller.finish(action, result)

        def poll(self):
            return self._controller.poll()
    globals()['EasyTierPage'] = EasyTierPage
    return EasyTierPage
