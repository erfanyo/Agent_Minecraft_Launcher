"""Qt Quick page for Terracotta lobbies. Invitation credentials stay in this page."""
import os
import threading
import time

from PySide6.QtCore import QObject, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtGui import QDesktopServices
from launcher_app.ui.file_picker import pick_file

from launcher_app.core.i18n import t
from launcher_app.features import lan_bridge as lan
from launcher_app.instances.instances import scan_instances, detect_running_clients
from launcher_app.online.room_bookmarks import RoomBookmarks, connection_difficulty


def _initial_nodes():
    return [list(lan.TERRACOTTA_PUBLIC_NODES), [lan.TERRACOTTA_PUBLIC_NODES[0]],
            [lan.TERRACOTTA_PUBLIC_NODES[1]], []]


def terracotta_properties(api) -> dict:
    """Initial properties for Terracotta.qml (shared by shared scene and wrapper)."""
    from settings import load_settings
    settings = load_settings()
    name = settings.get("username") or "Player"
    if settings.get("login_method") == "microsoft":
        name = (settings.get("ms_credentials") or {}).get("username") or name
    nodes = _initial_nodes()
    selected = api.get_config("terracotta_public_nodes", nodes[0])
    from .terracotta_labels import labels
    return {
        "labels": labels(), "nodeIndex": nodes.index(selected) if selected in nodes else 0,
        "nickname": str(api.get_config("terracotta_player", name) or name),
        "statusText": lan._install_state["terracotta"] or t("创建或加入大厅时会自动准备 Terracotta。"),
        "binaryPath": lan._terracotta_path,
    }


class TerracottaController(QObject):
    """Embedded Terracotta controller for an existing Terracotta.qml root.

    ``host`` is the QWidget used for native file dialogs, window lookup and
    visibility checks (the standalone wrapper itself, or OnlineCenter).
    """

    roomStatus = Signal(bool, str)
    finished = Signal(str, int, object)
    progress = Signal(str)
    binaryReady = Signal(str)
    monitor_background = False

    def __init__(self, api, scene, host, parent=None):
        super().__init__(parent if parent is not None else scene)
        self.api = api
        self.page = scene
        self.host = host
        self.nodes = _initial_nodes()
        self.store = RoomBookmarks(api.data_path("room-invitations.json"))
        self.bookmarks = []
        self.instances = []
        self._terracotta_instance = None
        self.last_join = None
        self.pending_host = None
        self.generation = 0
        self.inflight = set()
        self.stage = ""
        self.since = time.monotonic()
        self.saved_address = self.disconnect_notice = self.install_message = ""
        self.page.request.connect(self.action)
        self.page.nodeChosen.connect(lambda i: api.set_config("terracotta_public_nodes", self.nodes[i]))
        self.page.instanceChosen.connect(self.port_status)
        self.page.nameSaved.connect(lambda name: api.set_config("terracotta_player", name.strip()))
        self.finished.connect(self.finish)
        self.progress.connect(self.set_status)
        self.binaryReady.connect(self.save_binary)
        self.refresh_bookmarks()
        self.timer = QTimer(self, interval=2500)
        self.timer.timeout.connect(self.tick)
        self.timer.start()
        QTimer.singleShot(0, self.tick)

    def rootObject(self):
        return self.page

    def window(self):
        if self.host is not None and hasattr(self.host, "window"):
            return self.host.window()
        return self.page.window()

    def isVisible(self):
        if self.host is None:
            return bool(self.page.property("visible"))
        host_visible = True
        if hasattr(self.host, "isVisible"):
            host_visible = bool(self.host.isVisible())
        return bool(host_visible and self.page.property("visible"))

    @Slot(str)
    def set_status(self, text):
        self.page.setProperty("statusText", text)

    @Slot(str)
    def save_binary(self, path):
        lan._terracotta_path = path
        self.api.set_config("terracotta_binary", path)
        self.page.setProperty("binaryPath", path)
        self.page.setProperty("recovery", False)

    def work(self, kind, func):
        if kind in self.inflight:
            return
        self.inflight.add(kind)
        generation = self.generation
        def worker():
            try:
                result = func()
            except Exception as exc:
                result = exc
            try:
                self.finished.emit(kind, generation, result)
            except RuntimeError:
                pass
        threading.Thread(target=worker, daemon=True).start()

    def tick(self):
        root = self.window()
        if self.isVisible():
            self.page.setProperty("hasLog", bool(lan._terracotta_port))
            message = lan._install_state["terracotta"]
            if message and message != self.install_message and not self.page.property("busy") and not lan._terracotta_port:
                self.install_message = message
                self.set_status(message)
                self.page.setProperty("recovery", "失败" in message)
            if hasattr(root, "game_dir_for") and "instances" not in self.inflight:
                instances = scan_instances()
                directories = {i["id"]: root.game_dir_for(i["id"]) for i in instances}
                def scan():
                    clients = detect_running_clients(directories, inspect_ports=True)
                    return instances, [c for c in clients if c.get("window_visible", True)]
                self.work("instances", scan)
        if lan._terracotta_port and not self.page.property("busy"):
            generation = self.generation
            def poll():
                with lan._terracotta_lock:
                    if self.generation == generation:
                        return self.fetch()
            self.work("poll", poll)

    @staticmethod
    def fetch():
        state = lan.terracotta_state()
        if isinstance(state, dict) and state.get("state") == "exception":
            lan.terracotta_leave()
            return dict(state, _amcl_left=True)
        return state

    def update_instances(self, known, clients):
        if self.page.property("active") or self.page.property("busy"):
            return
        root = self.window()
        running = sorted(set(getattr(root, "_running_instances", [])) | {c["id"] for c in clients})
        data = {i["id"]: i for i in known}
        for client in clients:
            data[client["id"]] = dict(data.get(client["id"], {}), **client)
        previous = (self.selected_instance() or {}).get("id")
        home = getattr(root, "home_panel", None)
        selected = (home.current_instance() or {}).get("id") if home else None
        preferred = next((i for i in (previous, selected) if i in running), running[0] if len(running) == 1 else None)
        self.instances = [data.get(i, {"id": i}) for i in running]
        self.page.setProperty("instanceNames", [t("请选择已启动实例") if running else t("未检测到已启动实例")]
                              + [str(i.get("name") or i["id"]) for i in self.instances])
        index = running.index(preferred) + 1 if preferred else 0
        self.page.setProperty("instanceIndex", index)
        self.port_status(index)

    def selected_instance(self):
        index = self.page.property("instanceIndex") - 1
        return self.instances[index] if 0 <= index < len(self.instances) else None

    @Slot(int)
    def port_status(self, index):
        data = self.instances[index - 1] if 0 < index <= len(self.instances) else {}
        ports = data.get("lan_ports")
        message = (t("局域网端口：") + "、".join(map(str, ports)) if ports else
                   t("局域网端口：无法读取进程端口，仍可由陶瓦扫描。") if data.get("port_detection_unavailable") else
                   t("局域网端口：暂未检测到；已开放时仍可继续创建大厅。"))
        self.page.setProperty("portStatus", message)

    def refresh_bookmarks(self, identity=None):
        try:
            self.bookmarks = self.store.load()
        except Exception:
            self.bookmark_error()
            return
        rows = [{"name": b.name, "label": b.name + " · " + (t("房主") if b.role == "host" else t("加入者")),
                 "host": b.role == "host"} for b in self.bookmarks]
        self.page.setProperty("bookmarkRows", rows)
        self.page.setProperty("bookmarkIndex", next((i+1 for i,b in enumerate(self.bookmarks) if b.identity == identity), 0))

    def bookmark_error(self):
        self.set_status(t("房间收藏读写失败，请检查本机文件权限。"))

    @Slot(str, str)
    def action(self, action, value=""):
        p = self.page
        if action == "log" and lan._terracotta_port:
            QDesktopServices.openUrl(QUrl(f"http://127.0.0.1:{lan._terracotta_port}/log?fetch=true"))
            return
        if action == "copy":
            QGuiApplication.clipboard().setText(value)
            return
        if p.property("busy"):
            return
        index = p.property("bookmarkIndex") - 1
        bookmark = self.bookmarks[index] if 0 <= index < len(self.bookmarks) else None
        if action in ("rename", "save", "remove"):
            try:
                if action == "rename" and bookmark and value.strip():
                    self.store.rename(bookmark.identity, value)
                    self.refresh_bookmarks(bookmark.identity)
                elif action == "save" and value.strip():
                    code = p.property("hallCode") if p.property("active") else p.property("joinCode")
                    if code.strip():
                        item = self.store.add(value, "host" if self.stage.startswith("host-") else "guest", code)
                        self.refresh_bookmarks(item.identity)
                elif action == "remove" and bookmark:
                    self.store.remove(bookmark.identity)
                    self.refresh_bookmarks()
            except Exception:
                self.bookmark_error()
            return
        if action == "choose":
            path = pick_file(self.host, t("选择 Terracotta 官方程序"), p.property("binaryPath"), t("程序 (*.exe);;所有文件 (*)"))
            if path:
                self.save_binary(path)
                self.set_status(t("程序已选择；创建或加入大厅时启动 Terracotta。"))
            return
        code = p.property("joinCode").strip()
        if action == "bookmark":
            if not bookmark or p.property("active"):
                return
            action, code = ("host" if bookmark.role == "host" else "join"), bookmark.code
        elif action == "host":
            code = ""
        if action == "host" and not (self.selected_instance() or {}).get("lan_ports"):
            self.pending_host = code
            p.setProperty("confirmHost", True)
            return
        if action == "confirmHost":
            if self.pending_host is None:
                return
            action, code, self.pending_host = "host", self.pending_host, None
            p.setProperty("confirmHost", False)
        if action not in ("host", "join", "leave", "retry", "download"):
            return
        player = p.property("nickname").strip()
        nodes = list(self.nodes[p.property("nodeIndex")])
        if action == "retry":
            if not self.last_join:
                return
            code, player, nodes = self.last_join
            action = "join"
        if action == "join":
            if not code:
                self.set_status(t("请输入大厅编号。"))
                return
            self.last_join = code, player, nodes
        elif action == "host":
            self.last_join = None
        if action in ("host", "join"):
            self._terracotta_instance = self.selected_instance()
            self.api.set_config("terracotta_player", player)
        self.generation += 1
        self.disconnect_notice = ""
        p.setProperty("busy", True)
        self.set_status(t("Terracotta：正在处理…"))
        binary = p.property("binaryPath").strip()
        destination = self.api.data_path("terracotta")
        def operate():
            with lan._terracotta_lock:
                if action == "download":
                    return lan.download_terracotta(destination, self.progress.emit)
                path = binary
                if action != "leave" and not os.path.isfile(path):
                    self.progress.emit("正在自动准备 Terracotta…")
                    path = lan.download_terracotta(destination, self.progress.emit)
                    self.binaryReady.emit(path)
                lan.terracotta_connect(path)
                if action == "join":
                    lan.terracotta_leave()
                    lan.terracotta_join(code, player, nodes)
                elif action == "host":
                    lan.terracotta_host(player, nodes, room=code or None)
                else:
                    lan.terracotta_leave()
                return self.fetch()
        self.work(action, operate)

    @Slot(str, int, object)
    def finish(self, kind, generation, result):
        self.inflight.discard(kind)
        if kind == "instances":
            if not isinstance(result, Exception):
                self.update_instances(*result)
            return
        if generation != self.generation or kind == "poll" and self.page.property("busy"):
            return
        if kind != "poll":
            self.page.setProperty("busy", False)
        if isinstance(result, Exception):
            if kind == "download":
                self.set_status(t("下载失败：") + str(result))
                self.page.setProperty("recovery", True)
                return
            if kind != "poll" or not lan._terracotta_port:
                self.display({"state": "waiting"})
            self.page.setProperty("address", "")
            self.set_status(t("陶瓦操作失败，请检查程序、房间信息和网络后重试。"))
            self.page.setProperty("membersTitle", t("大厅成员 · 状态读取失败"))
            if not os.path.isfile(lan._terracotta_path):
                self.page.setProperty("recovery", True)
        elif kind == "download":
            self.save_binary(result)
            self.set_status(t("Terracotta 已下载并通过 SHA-256 校验；可直接创建或加入大厅。"))
        elif isinstance(result, dict):
            self.display(result)
        else:
            self.set_status(t("Terracotta 返回了无法识别的状态"))

    def display(self, state):
        stage = str(state.get("state") or "")
        if stage != self.stage:
            self.since = time.monotonic()
        self.stage = stage
        active = stage.startswith(("host-", "guest-"))
        p = self.page
        p.setProperty("stage", stage)
        if active:
            p.setProperty("joining", False)
            p.setProperty("confirmHost", False)
        p.setProperty("canRetry", bool(self.last_join) and not active)
        code = state.get("room") or (self.last_join[0] if self.last_join and stage.startswith("guest-") else "")
        if code or not active:
            p.setProperty("hallCode", str(code))
        address = str(state.get("url") or "") if stage == "guest-ok" else ""
        p.setProperty("address", address)
        if stage == "waiting":
            self.saved_address = ""
        profiles = [i for i in (state.get("profiles") or []) if isinstance(i, dict)]
        roles = {"HOST": "房主", "LOCAL": "本机", "GUEST": "加入者"}
        p.setProperty("members", [{"name": str(i.get("name") or "未命名"),
                                  "detail": roles.get(i.get("kind"), "成员") + " | " + str(i.get("vendor") or "未知")} for i in profiles])
        members_title = (t("大厅成员 · {v0} 人").format(v0=len(profiles)) if profiles else
                         t("大厅成员 · 正在获取信息") if active else t("大厅成员 · 尚未连接"))
        p.setProperty("hasLog", bool(lan._terracotta_port))
        self.roomStatus.emit(stage in ("host-ok", "guest-ok"),
                             t("陶瓦连接失败，请检查房间状态。") if stage == "exception" else "")
        messages = {
            'waiting': '已就绪，可创建或加入大厅。',
            'host-scanning': '正在查找游戏开放的局域网端口…',
            'host-starting': '已找到游戏，正在建立大厅…',
            'host-ok': '大厅已就绪，请分享大厅编号。',
            'guest-connecting': '正在查找并连接大厅…',
            'guest-starting': '大厅码有效，正在通过陶瓦内置 EasyTier 连接房主…',
            'guest-ok': '已连接；可在 Minecraft 多人游戏中使用下方本机地址。',
        }
        message = 'Terracotta：' + messages.get(stage, str(state.get('message') or stage or '未知状态'))
        guest_address = address.strip()
        if stage == 'guest-ok' and guest_address and guest_address != self.saved_address:
            try:
                save_message = lan._save_join_address_to_selected_instance(self, guest_address)
                message += '\n' + save_message
                if not save_message.startswith('选择一个游戏实例'):
                    self.saved_address = guest_address
            except Exception as exc:
                message += f'\n无法写入多人游戏列表：{exc}'
        errors = {0: '无法连接房主，检查房主是否仍在大厅及网络是否可达',
                  1: '房主连接已断开', 2: '陶瓦内置 EasyTier 进程异常退出',
                  3: '房主的陶瓦内置 EasyTier 进程异常退出',
                  4: '游戏局域网服务连接断开，请重新开放局域网',
                  5: '大厅服务返回了无法识别的数据'}
        if stage == 'exception':
            message = '陶瓦连接失败：' + errors.get(state.get('type'), '未知错误，请查看陶瓦日志')
            if state.get('_amcl_left'):
                message += '\n已自动退出大厅，可以重新创建或加入。'
                self.disconnect_notice = message
                members_title = t('大厅成员 · 已退出')
        elif stage == 'waiting' and self.disconnect_notice:
            message = self.disconnect_notice
        elapsed = int(time.monotonic() - self.since)
        if stage in ('guest-connecting', 'guest-starting', 'host-starting'):
            message += f'（{elapsed} 秒）'
            if elapsed >= 30:
                message += '\n连接耗时较长：请确认房主仍在大厅、已开放局域网，并检查双方防火墙 / 网络限制。'
        if 'difficulty' in state:
            message += t('\n网络连接难度：') + t(connection_difficulty(state) or '未知')
            message += '\n' + t('连接难度不代表成功率，也不能据此判断实际使用直连还是中继。')
        if stage == 'exception' or (stage in ('guest-connecting', 'guest-starting', 'host-starting') and elapsed >= 30):
            message += '\n' + t('可重试或更换公共节点；仍失败时可尝试支持中继的其他联机方案。')
        p.setProperty("membersTitle", members_title)
        p.setProperty("connection", message)
        self.set_status("")




def __getattr__(name):
    # Legacy QQuickWidget wrapper; production uses TerracottaController in the shared scene.
    if name != "TerracottaPage":
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_surface import QuickSurface

    class TerracottaPage(QuickSurface):
        """Standalone QuickSurface wrapper; keeps the legacy widget page API."""

        roomStatus = Signal(bool, str)
        finished = Signal(str, int, object)
        progress = Signal(str)
        binaryReady = Signal(str)

        def __init__(self, api):
            super().__init__("Terracotta.qml", terracotta_properties(api))
            self.setObjectName("terracottaSettingsPage")
            self.setProperty("ai_pin_sensitive", True)
            self.api = api
            self.page = self.rootObject()
            self._controller = TerracottaController(api, self.page, self, parent=self)
            self._controller.roomStatus.connect(self.roomStatus)
            self._controller.finished.connect(self.finished)
            self._controller.progress.connect(self.progress)
            self._controller.binaryReady.connect(self.binaryReady)

        @property
        def monitor_background(self):
            return self._controller.monitor_background

        @monitor_background.setter
        def monitor_background(self, value):
            self._controller.monitor_background = value

        @property
        def nodes(self):
            return self._controller.nodes

        @nodes.setter
        def nodes(self, value):
            self._controller.nodes = value

        @property
        def store(self):
            return self._controller.store

        @store.setter
        def store(self, value):
            self._controller.store = value

        @property
        def bookmarks(self):
            return self._controller.bookmarks

        @bookmarks.setter
        def bookmarks(self, value):
            self._controller.bookmarks = value

        @property
        def instances(self):
            return self._controller.instances

        @instances.setter
        def instances(self, value):
            self._controller.instances = value

        @property
        def _terracotta_instance(self):
            return self._controller._terracotta_instance

        @_terracotta_instance.setter
        def _terracotta_instance(self, value):
            self._controller._terracotta_instance = value

        @property
        def last_join(self):
            return self._controller.last_join

        @last_join.setter
        def last_join(self, value):
            self._controller.last_join = value

        @property
        def pending_host(self):
            return self._controller.pending_host

        @pending_host.setter
        def pending_host(self, value):
            self._controller.pending_host = value

        @property
        def generation(self):
            return self._controller.generation

        @generation.setter
        def generation(self, value):
            self._controller.generation = value

        @property
        def inflight(self):
            return self._controller.inflight

        @inflight.setter
        def inflight(self, value):
            self._controller.inflight = value

        @property
        def stage(self):
            return self._controller.stage

        @stage.setter
        def stage(self, value):
            self._controller.stage = value

        @property
        def since(self):
            return self._controller.since

        @since.setter
        def since(self, value):
            self._controller.since = value

        @property
        def saved_address(self):
            return self._controller.saved_address

        @saved_address.setter
        def saved_address(self, value):
            self._controller.saved_address = value

        @property
        def disconnect_notice(self):
            return self._controller.disconnect_notice

        @disconnect_notice.setter
        def disconnect_notice(self, value):
            self._controller.disconnect_notice = value

        @property
        def install_message(self):
            return self._controller.install_message

        @install_message.setter
        def install_message(self, value):
            self._controller.install_message = value

        @property
        def timer(self):
            return self._controller.timer

        @timer.setter
        def timer(self, value):
            self._controller.timer = value

        def set_status(self, text):
            return self._controller.set_status(text)

        def save_binary(self, path):
            return self._controller.save_binary(path)

        def work(self, kind, func):
            return self._controller.work(kind, func)

        def tick(self):
            return self._controller.tick()

        def fetch(self):
            return self._controller.fetch()

        def update_instances(self, known, clients):
            return self._controller.update_instances(known, clients)

        def selected_instance(self):
            return self._controller.selected_instance()

        def port_status(self, index):
            return self._controller.port_status(index)

        def refresh_bookmarks(self, identity=None):
            return self._controller.refresh_bookmarks(identity)

        def bookmark_error(self):
            return self._controller.bookmark_error()

        def action(self, action, value=""):
            return self._controller.action(action, value)

        def finish(self, kind, generation, result):
            return self._controller.finish(kind, generation, result)

        def display(self, state):
            return self._controller.display(state)
    globals()["TerracottaPage"] = TerracottaPage
    return TerracottaPage
