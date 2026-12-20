# -*- coding: utf-8 -*-
"""
「我的版本」首页 —— 仿 PCL2 布局。

整体分左右两列:
- 左列(约 1/3):登录卡片(头像/昵称/登录方式 + 更改登录方式入口)、
  当前实例卡片(纯展示)、启动游戏大按钮,以及其下方的「启动器设置」与
  「管理 ▾」两个按钮(设置核心入口合并于此)。
- 右列(约 2/3):顶部标签页 —— 版本选择 / 启动器更新日志 / (未来)MC 社区动态。

本模块只做界面与「前端可自洽」的状态(如离线昵称修改),凡是需要启动器
能力(启动/实例管理/整体设置)的,统一通过信号抛给 MainWindow 处理,
避免这个面板反向依赖启动器内部状态。

对外暴露用于保持旧代码兼容的成员:
- .instance_list   —— 右列实例列表的非 Widget 原生模型
- .launch_btn      —— 左列「启动游戏」大按钮
- .refresh_btn     —— 右列「版本」标签里的刷新按钮(QPushButton)
"""
from __future__ import annotations
from launcher_app.ui.ui_notifications import task_notice, task_warning, inline_notice, inline_warning, action_question
from launcher_app.ui.task_center import task_question
import os
import sys
import threading
from pathlib import Path

from PySide6.QtCore import Qt, Signal, QUrl, QVariantAnimation
from PySide6.QtGui import (QBrush, QColor, QDesktopServices, QGuiApplication, QImageReader,
                           QPainter, QPixmap)
from launcher_app.ui.dialog_buttons import StandardButton

from launcher_app.ui.file_picker import pick_file, pick_folder
from launcher_app.core.i18n import t
from settings import load_settings, save_settings
from launcher_app.ui.ui_style import (current_color, hover_bg, list_style,
                      accent_color, is_dark_mode, muted_color, panel_style,
                      success_color, text_color, set_style)

# 登录方式:offline(离线昵称)/ microsoft(微软正版,设备码流)
LOGIN_OFFLINE = "offline"
LOGIN_MICROSOFT = "microsoft"
_LOGIN_METHODS = [
    (LOGIN_OFFLINE, "离线模式", "正在使用:离线昵称,无需正版账号即可游玩"),
    (LOGIN_MICROSOFT, "微软正版登录", "用微软 Minecraft 账号登录,启动时用正版凭证"),
]
# 规划中的登录方式(仅展示,禁用,标注需后端支持)
_PLANNED_LOGIN = [
    ("yggdrasil", "外置登录(皮肤站)", "外置登录 / 皮肤站支持规划中。"),
]

# 头像占位用色板(沿用启动器现有封面色)
_AVATAR_PALETTE = ["#5B8DEF", "#6BCB77", "#FF6B6B", "#FFD93D", "#B980F0",
                   "#4ECDC4", "#F78FB3", "#82B74B", "#E07B54", "#3E7CB1"]

# 头像尺寸:默认 64,窗口/卡片很小时主动缩小,避免与昵称/登录方式重叠
_AVATAR_BASE = 64
_AVATAR_MIN = 28
# 头像随卡片实际高度缩放:高度越紧,头像越小(避免卡在内容最小高度上不缩)
_AVATAR_SCALE = 0.5


def _avatar_pixmap(name: str, size: int = _AVATAR_BASE) -> QPixmap:
    """按昵称生成一个方形占位头像。

    后期接入真实皮肤/头像系统:只要换成按玩家皮肤生成 pixmap(签名同 `(name, size)`),
    这里即可无缝替换为皮肤头像,无需改动调用方。
    """
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    idx = sum(ord(c) for c in (name or "?")) % len(_AVATAR_PALETTE)
    painter.setBrush(QBrush(QColor(_AVATAR_PALETTE[idx])))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRect(0, 0, size, size)
    painter.setPen(QColor("white"))
    font = painter.font()
    font.setPointSizeF(size * 0.42)
    font.setBold(True)
    painter.setFont(font)
    painter.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, (name or "?")[:1].upper())
    painter.end()
    return pix


def _server_fallback_pixmap(size: int = _AVATAR_BASE) -> QPixmap:
    """Theme-aware pixel server/community node used when no server icon exists."""
    root = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parents[2]))
    asset = root / 'icons' / (
        'server_cabinet_dark.png' if is_dark_mode() else 'server_cabinet_light.png')
    image = QPixmap(str(asset))
    if not image.isNull():
        return image.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.FastTransformation)
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    unit = max(1, size // 8)
    offset = (size - unit * 8) // 2
    accent = QColor(accent_color())
    panel = QColor(muted_color())
    edge = QColor(text_color())
    light = QColor(success_color())

    # Two compact server units. Their hard 8×8 grid keeps a Minecraft-like
    # silhouette while the colors come from AMCL's active theme.
    for y in (0, 5):
        painter.fillRect(offset + unit, offset + unit * y, unit * 6, unit * 3, edge)
        painter.fillRect(offset + unit * 2, offset + unit * (y + 1), unit * 4, unit, panel)
        painter.fillRect(offset + unit * 5, offset + unit * (y + 1), unit, unit, light)
        painter.fillRect(offset + unit, offset + unit * (y + 2), unit * 6, unit, accent)

    # A hub and two peers: generic enough for any server, but visibly conveys
    # multiplayer/community rather than a Mojang-owned block texture.
    painter.fillRect(offset + unit * 3, offset + unit * 3, unit * 2, unit * 2, accent)
    painter.fillRect(offset, offset + unit * 3, unit, unit * 2, edge)
    painter.fillRect(offset + unit * 7, offset + unit * 3, unit, unit * 2, edge)
    painter.fillRect(offset + unit, offset + unit * 3, unit * 2, unit, accent)
    painter.fillRect(offset + unit * 5, offset + unit * 3, unit * 2, unit, accent)
    painter.end()
    return pix


def _server_avatar_pixmap(server, size: int = _AVATAR_BASE) -> QPixmap:
    """Use the standard 64×64 server icon, with a safe local fallback."""
    try:
        root = (server or {}).get('path')
        if not root:
            raise ValueError('no selected server')
        icon = Path(root, 'server-icon.png')
        if (not icon.is_file() or icon.is_symlink()
                or icon.stat().st_size > 1024 * 1024):
            raise ValueError('missing or unusually large server icon')
        reader = QImageReader(str(icon))
        reader.setDecideFormatFromContent(True)
        dimensions = reader.size()
        if dimensions.width() != 64 or dimensions.height() != 64:
            raise ValueError('server-icon.png must be 64×64')
        image = reader.read()
        if image.isNull():
            raise ValueError('invalid server icon')
        return QPixmap.fromImage(image).scaled(
            size, size, Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation)
    except (OSError, TypeError, ValueError):
        return _server_fallback_pixmap(size)


from launcher_app.ui.workspace.quick_dialog import QuickDialog


from launcher_app.ui.workspace.quick_image import pixmap_url


class AccountSurfaceController:
    @staticmethod
    def account_labels():
        from launcher_app.ui.theme_icon import theme_icon
        return dict(online=t("正版"), offline=t("离线"), skin=t("皮肤画板"),
                    shirt=pixmap_url(theme_icon("shirt", 20).pixmap(20, 20)),
                    offlinePrompt=t("VERSION_HOME_OFFLINE_IN_GAME_NAME"),
                    offlineAddTitle=t('添加离线账号'),
                    offlineRenameTitle=t("VERSION_HOME_EDIT_OFFLINE_NAME_TITLE"),
                    offlineRemoveTitle=t('移除离线账号'),
                    offlineRemovePrompt=t('从启动器移除当前离线昵称？存档文件不会删除。'),
                    offlineRemoveConfirm=t('移除'),
                    onlineRemoveTitle=t('移除正版账号'),
                    onlineRemovePrompt=t('从本机移除当前正版账号的登录凭证？再次使用需要重新授权。'),
                    onlineRemoveConfirm=t('移除'),
                    offlineConfirm=t("确定"),
                    offlineCancel=t("取消"))

    def bind_account(self, form):
        self.form = form
        self._avatar_size = _AVATAR_BASE
        self._server_mode = False
        self._server = None
        self._avatar_ready.connect(self._apply_avatar_bytes)
        self.form.populate.connect(self._populate_accounts)
        self.form.action.connect(self._account_action)
        self.refresh()

    def _dialog_parent(self):
        return self if getattr(self, "isWidgetType", lambda: False)() else getattr(self, "host", self)

    def _populate_accounts(self, online):
        from launcher_app.core.accounts import offline_names, microsoft_accounts
        settings = load_settings()
        rows = []
        def add(key, label, value="", account=False, current=False, enabled=True):
            rows.append(dict(key=key, label=label, value=value, account=account, current=current, enabled=enabled))
        if online:
            active = str((settings.get("ms_credentials") or {}).get("uuid") or "").replace("-", "").lower()
            for account in microsoft_accounts(settings):
                uuid = account["uuid"]
                add("selectOnline", account.get("username") or "Minecraft", uuid, True,
                    str(uuid).replace("-", "").lower() == active)
            add("addOnline", t("添加正版账号…"))
            if active:
                add("website", t("🌐 换皮肤 / 我的账号"))
                add("removeOnline", t("移除当前正版账号…"))
        else:
            names = offline_names(settings)
            for name in names:
                add("selectOffline", name, name, True, name == settings.get("username"))
            add("addOffline", t("添加离线账号…"))
            add("rename", t("修改当前离线昵称…"))
            add("removeOffline", t("移除当前离线账号…"), enabled=len(names) > 1)
        self.form.setProperty("options", rows)

    def _account_action(self, key, value):
        if key == "selectOffline":
            self._choose_offline_account(value)
        elif key == "selectOnline":
            self._choose_microsoft_account(value)
        elif key == "addOffline":
            self._add_offline_account(value)
        elif key == "rename":
            self._change_offline_name(value)
        elif key == "removeOffline":
            self._remove_offline_account()
        elif key == "removeOnline":
            self._logout_microsoft()
        else:
            actions = dict(online=self._select_online_mode, offline=self._select_offline_mode,
                           addOnline=self._do_microsoft_login, website=self._open_minecraft_account,
                           skin=self.open_skin_studio)
            actions[key]()

    def skin_anchor(self):
        from PySide6.QtCore import QObject, QPointF
        button = self.form.findChild(QObject, "skinButton")
        return button.mapToScene(QPointF(button.width()/2, button.height()/2)).toPoint()

    def open_skin_studio(self):
        host = self._dialog_parent()
        form = getattr(self, "form", None)
        button = None
        if form is not None:
            try:
                from PySide6.QtCore import QObject
                button = form.findChild(QObject, "skinButton")
            except (AttributeError, TypeError, RuntimeError):
                button = None
        host.window().open_skin_editor(button if button is not None else host)

    def _choose_microsoft_account(self, uuid):
        from launcher_app.core.accounts import select_microsoft
        select_microsoft(uuid)
        self.refresh()
        self.changed.emit()

    def _choose_offline_account(self, name):
        from launcher_app.core.accounts import select_offline
        select_offline(name)
        self.refresh()
        self.changed.emit()

    def _select_online_mode(self):
        settings = load_settings()
        if (settings.get('ms_credentials') or {}).get('uuid'):
            self._use_microsoft_account()
        else:
            from launcher_app.core.accounts import microsoft_accounts
            accounts = microsoft_accounts(settings)
            if accounts:
                self._choose_microsoft_account(accounts[0]['uuid'])
            else:
                self.refresh()
                self._do_microsoft_login()

    def _select_offline_mode(self):
        self._play_offline_keep_creds()

    def refresh(self):
        """根据最新设置刷新:头像/昵称/登录方式。"""
        if self._server_mode:
            return
        self._settings = load_settings()
        method = self._settings.get("login_method", LOGIN_OFFLINE)
        force_online = self._settings.get("microsoft_login", True)
        cred = self._settings.get("ms_credentials") or {}
        has_creds = bool(cred.get("uuid"))
        allow_offline = (not force_online) or has_creds
        self.form.setProperty("offlineAllowed", allow_offline)
        self.form.setProperty("offlineHint", t("请先登录正版账号") if not allow_offline else t("切换到离线昵称，保留正版凭证"))
        self.form.setProperty("online", method == LOGIN_MICROSOFT or not allow_offline)
        logged_in = (method == LOGIN_MICROSOFT) and has_creds
        if logged_in:
            name = cred.get("username", "Minecraft")
        elif has_creds:
            name = self._settings.get("username", "Steve") or "Steve"   # 离线昵称
        elif force_online:
            name = "未登录正版"
        else:
            name = self._settings.get("username", "Steve") or "Steve"
        self._name = name
        self.form.setProperty("avatar", pixmap_url(_avatar_pixmap(name, self._avatar_size)))
        self.form.setProperty("playerName", name)
        # 状态文案
        if logged_in:
            self.form.setProperty("status", t("VERSION_HOME_MS_SIGNED_IN"))
        elif has_creds:
            self.form.setProperty("status", t("VERSION_HOME_OFFLINE_NAME_EDITABLE"))
        elif force_online:
            self.form.setProperty("status", t("未登录正版 · 点下方“正版”登录"))
        elif method == LOGIN_OFFLINE:
            self.form.setProperty("status", t("VERSION_HOME_OFFLINE_NAME_EDITABLE"))
        else:
            label = next((lbl for key, lbl, _tp in _LOGIN_METHODS if key == method),
                         "离线模式")
            self.form.setProperty("status", label)
        # 正版模式显示当前账号的皮肤；迟到的旧账号头像会被忽略。
        if logged_in:
            self._fetch_avatar_async(cred.get("uuid", ""))

    def _fetch_avatar_async(self, uuid_str: str):
        """后台拉正版头像(不卡 UI);成功后换掉占位头像。"""
        if not uuid_str:
            return
        size = max(28, self._avatar_size)
        def worker():
            try:
                from launcher_app.core.microsoft_auth import download_player_avatar
                data = download_player_avatar(uuid_str, size)
                if data:
                    # 用 Signal 把字节送回主线程(Qt 自动 queued 到 GUI 线程);
                    # 不要在此线程直接建 QPixmap,会在 GUI 线程外失效。
                    self._avatar_ready.emit(uuid_str, data)
            except Exception:
                pass
        threading.Thread(target=worker, daemon=True).start()

    def _apply_avatar_bytes(self, uuid_str: str, data: bytes):
        """主线程根据字节构建/缩放 QPixmap 并设置到头像。"""
        if (self._server_mode or self._settings.get("login_method") != LOGIN_MICROSOFT
                or (self._settings.get("ms_credentials") or {}).get("uuid") != uuid_str):
            return
        try:
            from PySide6.QtGui import QPixmap as _QPixmap
            from PySide6.QtCore import QByteArray as _QBA
            pm = _QPixmap()
            if pm.loadFromData(_QBA(data)) and not pm.isNull():
                self.form.setProperty("avatar", pixmap_url(pm))
        except Exception:
            pass

    def set_server_mode(self, server=None):
        self._server_mode = True
        self._server = server
        self.form.setProperty("server", True)
        self.form.setProperty("playerName", "Server")
        self.refresh_visual()

    def set_player_mode(self):
        if self._server_mode:
            self._server_mode = False
            self._server = None
            self.form.setProperty("server", False)
            self.refresh()

    def refresh_visual(self):
        if self._server_mode:
            self.form.setProperty("avatar", pixmap_url(_server_avatar_pixmap(self._server, self._avatar_size)))

    def _offline_editor_error(self, message):
        self.form.setProperty("offlineEditorError", message)

    def _close_offline_editor(self):
        self.form.setProperty("offlineEditorVisible", False)
        self.form.setProperty("offlineEditorError", "")
        self.form.setProperty("offlineEditorMode", "")
        self.form.setProperty("offlineEditorText", "")

    def _change_offline_name(self, new_name: str = ""):
        """修改当前离线账号的昵称，保留其他离线账号。"""
        from launcher_app.core.accounts import offline_names
        from settings import update_settings
        cur = load_settings().get("username", "Steve")
        new = (new_name or "").strip()
        if not self._valid_offline_name(new):
            self._offline_editor_error(t("昵称需为 3–16 位英文字母、数字或下划线。"))
            return
        names = offline_names(load_settings())
        if new.casefold() != cur.casefold() and any(
                name.casefold() == new.casefold() for name in names):
            self._offline_editor_error(t("这个离线昵称已在列表中，直接从下拉框切换即可。"))
            return
        def change(settings):
            settings["offline_accounts"] = [new if item.casefold() == cur.casefold() else item
                                            for item in offline_names(settings)]
            settings["username"] = new
        update_settings(change)
        self.refresh()
        self._close_offline_editor()
        self.changed.emit()

    def _valid_offline_name(self, name):
        import re
        if re.fullmatch(r"[A-Za-z0-9_]{3,16}", name or ""):
            return True
            inline_warning(self._dialog_parent(), t('离线昵称无效'), t('昵称需为 3–16 位英文字母、数字或下划线。'))
        return False

    def _add_offline_account(self, name: str = ""):
        from launcher_app.core.accounts import offline_names, select_offline
        name = (name or "").strip()
        if not self._valid_offline_name(name):
            self._offline_editor_error(t("昵称需为 3–16 位英文字母、数字或下划线。"))
            return
        if any(existing.casefold() == name.casefold() for existing in offline_names(load_settings())):
            self._offline_editor_error(t("这个昵称已在列表中，直接从下拉框切换即可。"))
            return
        select_offline(name)
        self.refresh()
        self._close_offline_editor()
        self.changed.emit()

    def _remove_offline_account(self):
        from launcher_app.core.accounts import remove_offline
        name = load_settings().get("username", "Steve")
        remove_offline(name)
        self.refresh()
        self._close_offline_editor()
        self.changed.emit()

    # ---- 微软正版登录 ----
    def _do_microsoft_login(self):
        """后台申请设备码、轮询授权；慢网络不阻塞启动器界面。"""
        from launcher_app.core.microsoft_auth import MsAuth
        from PySide6.QtCore import QObject, Signal as _Sig, QTimer

        class _Bridge(QObject):
            code_ready = _Sig(object)
            done = _Sig(object)
            fail = _Sig(str)

        # The shared home scene mixes this controller into a plain Python
        # AccountCard controller, so it is not a QObject. Parent the Qt bridge
        # to the host when embedded; the legacy QWidget LoginCard can parent
        # itself as before.
        parent = self if isinstance(self, QObject) else getattr(self, "host", None)
        bridge = _Bridge(parent)
        auth = MsAuth()
        state = {"code": "", "url": "", "closed": False}
        dlg = QuickDialog(self._dialog_parent(), "AccountDialog.qml", t("微软登录 · 请在浏览器完成授权"), (520, 300), dict(
            instruction=t("正在连接微软账号服务…"),
            hint=t("网络慢时可能需要稍等。授权网页也可在手机上打开，启动器仍需连接微软与 Minecraft 服务。"),
            labels=dict(copy=t("复制代码"), copyUrl=t("复制网址"), open=t("打开授权页面"), cancel=t("取消"))))
        dlg.setFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        form = dlg.content

        def code_ready(info):
            if state["closed"]:
                return
            state["code"] = str(info.get("user_code") or "").strip()
            state["url"] = info.get("verification_uri", "")
            form.setProperty("instruction", t("请在浏览器输入设备代码，授权后保持此窗口打开："))
            form.setProperty("code", state["code"])
            form.setProperty("urlText", state["url"])
            if state["url"]:
                QDesktopServices.openUrl(QUrl(state["url"]))

        def finish(result):
            if state["closed"]:
                return
            dlg.close()
            self._finish_ms_login(result)

        def failed(message):
            if state["closed"]:
                return
            dlg.close()
            inline_warning(self._dialog_parent(), t('微软登录'), message)

        bridge.code_ready.connect(code_ready)
        bridge.done.connect(finish)
        bridge.fail.connect(failed)
        def copy_value(is_code):
            value = state["code" if is_code else "url"]
            if state["closed"] or not value:
                return
            clipboard = QGuiApplication.clipboard()
            clipboard.setText(value)
            if clipboard.text() != value:
                form.setProperty("hint", t("无法写入系统剪贴板，请重试或选中上方设备代码，按 Ctrl+C 复制。"))
            else:
                form.setProperty("hint", t("设备代码已复制，请在微软授权网页中粘贴。授权后保持此窗口打开。") if is_code else t("已复制"))
        form.copyRequested.connect(copy_value)
        form.openUrl.connect(lambda: QDesktopServices.openUrl(QUrl(state["url"])))
        def worker():
            try:
                info = auth.start_device_code()
                if state["closed"]:
                    return
                bridge.code_ready.emit(info)
                result = auth.await_token()
                if not state["closed"]:
                    bridge.done.emit(result)
            except Exception as error:
                if not state["closed"]:
                    bridge.fail.emit(f"{error}\n\n请确认能连接 login.live.com、Xbox Live 和 Minecraft 服务；网络较慢时可稍后重试。")

        dlg.visibleChanged.connect(lambda visible: state.update(closed=True) if not visible else None)
        owner = self if isinstance(self, QObject) else getattr(self, "host", None)
        if owner is not None:
            owner.destroyed.connect(dlg.close)
        threading.Thread(target=worker, daemon=True).start()
        try:
            dlg.exec()
        finally:
            state["closed"] = True
            auth.cancel()
            dlg.deleteLater()
            from shiboken6 import isValid
            if isValid(bridge):
                bridge.deleteLater()

    def _finish_ms_login(self, result: dict):
        """登录成功：按 UUID 加入正版账号列表，并设为当前账号。"""
        from launcher_app.core.accounts import save_microsoft_login
        save_microsoft_login(result)
        self.refresh()
        self.changed.emit()
        # 让主窗口也能用上(刷新标题栏/当前实例等)
        try:
            mw = QGuiApplication.focusWindow()
            if mw is not None and hasattr(mw, "_on_login_changed"):
                mw._on_login_changed()
        except Exception:
            pass

    def _open_minecraft_account(self):
        """打开官方 Minecraft 账号/换皮肤页面(正版皮肤只能在官网改)。"""
        QDesktopServices.openUrl(QUrl("https://www.minecraft.net/ms/account/profile"))

    def _logout_microsoft(self):
        """只移除当前正版账号，其他正版账号及存档不受影响。"""
        from launcher_app.core.accounts import remove_microsoft
        account = load_settings().get("ms_credentials") or {}
        uuid = account.get("uuid")
        if not uuid:
            return
        remove_microsoft(uuid)
        self.refresh()
        self._close_offline_editor()
        self.changed.emit()

    def _play_offline_keep_creds(self):
        """以离线昵称游玩:切离线但他【保留】正版凭证,可一键切回免重登。"""
        settings = load_settings()
        if settings.get("login_method") != LOGIN_OFFLINE:
            settings["login_method"] = LOGIN_OFFLINE
            save_settings(settings)          # 注意:不清 ms_credentials
            self.refresh()
            self.changed.emit()

    def _use_microsoft_account(self):
        """用保留的正版凭证切回正版(免重登;启动时若 token 过期会自动刷新)。"""
        settings = load_settings()
        if settings.get("login_method") != LOGIN_MICROSOFT:
            settings["login_method"] = LOGIN_MICROSOFT
            save_settings(settings)
            self.refresh()
            self.changed.emit()

    def _set_offline(self):
        """切到离线昵称(正版玩家可选;保留正版凭证,便于切回)。

        保留此方法以防外部调用;等价于 _play_offline_keep_creds。"""
        settings = load_settings()
        if settings.get("login_method") != LOGIN_OFFLINE:
            settings["login_method"] = LOGIN_OFFLINE
            save_settings(settings)          # 注意:不清 ms_credentials
            self.refresh()
            self.changed.emit()


class VersionHomeController:
    """Shared state and action logic for VersionHome; mixed into the QWidget view."""

    def _dialog_parent(self):
        return self if getattr(self, "isWidgetType", lambda: False)() else getattr(self, "host", self)

    # ---- MC 存储路径(游戏目录)下拉 ----
    def _game_dirs(self) -> list:
        """历史上的游戏目录列表(不含当前默认)。"""
        from settings import load_settings
        s = load_settings()
        return [p for p in (s.get("game_dirs_history") or []) if p.strip()]

    def _fill_game_dir_combo(self):
        from settings import load_settings
        from paths import GAME_DIR as _cur_game_dir, DEFAULT_GAME_DIR
        s = load_settings()
        cur = (s.get("game_dir") or _cur_game_dir or "").strip()
        rows = [{"label": t('当前:{v0}').format(v0=cur or '(默认)'), "path": cur}]
        rows.extend({"label": path, "path": path} for path in self._game_dirs() if path != cur)
        rows.append({"label": t("＋ 添加新路径…"), "path": "__add__"})
        self.storage_selector.rootObject().setProperty("paths", rows)
        self.storage_selector.rootObject().setProperty(
            "removable", self._game_dir_key(cur) != self._game_dir_key(DEFAULT_GAME_DIR))

    def _on_game_dir_changed(self, data):
        if data == "__add__":
            self._add_new_game_dir()
            return
        if data:
            self._set_game_dir(data)

    def _add_new_game_dir(self):
        """弹目录选择,把新路径加入历史并切换。"""
        import paths
        start = paths.GAME_DIR or paths.DEFAULT_GAME_DIR
        d = pick_folder(
            self._dialog_parent(), t('选择 MC 存储路径(.minecraft 目录)'), start)
        if not d:
            self._fill_game_dir_combo()   # 取消 → 恢复选择
            return
        self._set_game_dir(d, remember=True)

    @staticmethod
    def _game_dir_key(path):
        import os
        return os.path.normcase(os.path.abspath(os.path.normpath(path)))

    def _request_remove_game_dir(self):
        """共享页：在路径栏下方展开内联确认，不弹确认框。"""
        root = getattr(self, "_root", None)
        if root is None:
            self._remove_game_dir()
            return
        from settings import load_settings
        import paths
        settings = load_settings()
        current = (settings.get('game_dir') or paths.GAME_DIR).strip()
        root.setProperty("storageRemovePrompt",
                         t('从启动器列表移除这个路径？游戏文件和存档会保留。\n{v0}').format(v0=(current)))
        root.setProperty("storageRemovePending", True)

    def _remove_game_dir(self, confirm: bool = True):
        """只取消登记；磁盘上的实例、存档和配置保持原样。"""
        from settings import load_settings, save_settings
        import paths
        root = getattr(self, "_root", None)
        s = load_settings()
        current = (s.get('game_dir') or paths.GAME_DIR).strip()
        key = self._game_dir_key(current)
        if key == self._game_dir_key(paths.DEFAULT_GAME_DIR):
            if root is not None:
                root.setProperty("storageRemovePending", False)
            return
        if confirm and action_question(
                self._dialog_parent(), t('移除存储路径'),
                t('从启动器列表移除这个路径？\n\n{v0}\n\n游戏文件和存档会保留。移除后切换到其他路径。').format(v0=(current)),
                StandardButton.Yes | StandardButton.No,
                StandardButton.No) != StandardButton.Yes:
            if root is not None:
                root.setProperty("storageRemovePending", False)
            return
        history = [p for p in (s.get('game_dirs_history') or [])
                   if isinstance(p, str) and p.strip() and self._game_dir_key(p) != key]
        target = history[0] if history else paths.DEFAULT_GAME_DIR
        s['game_dirs_history'] = history
        s['game_dir'] = target
        save_settings(s)
        paths.set_game_dir(target)
        self._fill_game_dir_combo()
        if root is not None:
            root.setProperty("storageRemovePending", False)
        self.refresh_requested.emit()

    def _set_game_dir(self, path: str, remember: bool = True):
        """切换全局游戏目录:set_game_dir + 存设置 + 记录历史 + 刷新实例。"""
        from settings import load_settings, save_settings
        import paths
        path = (path or "").strip()
        if not path:
            return
        paths.set_game_dir(path)
        s = load_settings()
        s["game_dir"] = path
        if remember:
            hist = [p for p in (s.get("game_dirs_history") or []) if p.strip()]
            if path in hist:
                hist.remove(path)
            hist.insert(0, path)
            s["game_dirs_history"] = hist[:20]
        save_settings(s)
        self._fill_game_dir_combo()
        # 刷新实例列表 / 状态栏
        try:
            self.refresh_requested.emit()
        except Exception:
            pass

    def set_instance_count(self, n: int):
        self._set_section_label(self._version_tab_index, t("客户端"), n)

    def _set_server_count(self, count):
        self._set_section_label(self._server_tab_index, t("服务端"), count)

    def _set_section_label(self, index, label, count):
        title = f"{label} ({count})"
        if self.tabs.tabText(index) != title:
            self.tabs.setTabText(index, title)
            self.storage_selector.rootObject().setProperty(
                "sections", [self.tabs.tabText(i) for i in range(self.tabs.count())])

    def _on_home_tab_changed(self, index: int):
        from launcher_app.ui.ui_anim import reveal_content
        reveal_content(self.tabs.widget(index))
        if index == self._server_tab_index:
            self._set_server_mode(self.server_center.selected())
        else:
            self._set_client_mode()
        if index == self._version_tab_index:
            self.refresh_requested.emit()

    @staticmethod
    def _client_import_entries():
        return [
            {"key": "local", "label": t('从本地导入')},
            {"key": "cloud", "label": t('从网盘链接导入（正在努力完善功能）')},
        ]

    @staticmethod
    def _client_config_entries():
        entries = [
            {"key": "bridge", "label": t("VERSION_HOME_ONE_CLICK_BRIDGE"),
             "hint": t('下载并安装 bridge-mod(游戏内指令口 / 数据导出),需加载器')},
            {"key": "rcon", "label": t("VERSION_HOME_ONE_CLICK_RCON"),
             "hint": t('临时方案:需要 Lan Server Properties,进世界后按 ESC → 对局域网开放')},
        ]
        # 联机 mod(Essential/e4mc):点击时由主窗口判断实例版本是否支持。
        for slug, name in (("essential", "Essential(联机 mod)"),
                           ("e4mc", "e4mc(局域网联机 mod)")):
            entries.append({
                "key": slug, "label": t(f"一键配置 {name}", f"One-click {name}"),
                "hint": t('{v0}:按所选实例的版本+加载器判断是否支持,支持才安装').format(v0=name),
            })
        return entries

    def _server_manage_entries(self):
        return [
            {"key": "folder", "label": t('打开服务端文件夹')},
            {"separator": True},
            {"key": "jar", "label": t('手动指定启动 JAR（识别失败时）…')},
            {"key": "auto-jar", "label": t('恢复自动识别启动入口')},
            {"separator": True},
            {"key": "runtime", "label": t('补全运行库…')},
            {"key": "report", "label": t('查看候选审核报告…')},
            {"key": "repair", "label": t('启动测试并逐项修复…')},
            {"key": "restore-mods", "label": t('恢复本次测试停用的 Mod…')},
            {"key": "export", "label": t('导出可启动运行包（含运行库）…')},
            {"key": "refresh", "label": t('刷新服务端列表')},
        ]

    @staticmethod
    def _server_import_entries():
        """「导入服务端」的下拉:严格扫描 / 智能导入。"""
        return [
            {"key": "server", "label": t('导入服务端压缩包…')},
            {"key": "server-smart", "label": t('智能导入(识别作者资料与服务端)…')},
        ]

    def _on_import_primary(self):
        # 有菜单时 QML 已负责展开；智能导入模式没有菜单，点击即进入主流程。
        if not self._server_mode and not self.import_btn.menu_entries():
            self.import_modpack_requested.emit()

    def _on_import_command(self, command):
        if not self._server_mode:
            if command == "local":
                self.import_modpack_requested.emit()
            elif command == "cloud":
                self.import_cloud_requested.emit()
            return
        actions = {
            "folder": self.server_center.open_folder,
            "jar": self.server_center.choose_launch_jar,
            "auto-jar": self.server_center.use_automatic_launch_entry,
            "runtime": self.server_center.install_runtime,
            "report": self.server_center.show_candidate_report,
            "repair": self.server_center.start_repair_test,
            "restore-mods": self.server_center.restore_repair_mods,
            "export": self.server_center.export_runtime,
            "refresh": self.server_center.refresh,
        }
        action = actions.get(command)
        if action is not None:
            action()

    def _on_config_command(self, command):
        if self._server_mode:
            if command in ("server", "server-smart"):
                self._import_server(smart=command == "server-smart")
        elif command in ("bridge", "rcon", "essential", "e4mc"):
            self.one_click_config_requested.emit(command)

    def _on_launch_command(self, command):
        if self._server_mode and command == "force-stop":
            self.server_center.force_stop()

    def _set_server_mode(self, server=None):
        self._server_mode = True
        self.login_card.set_server_mode(server)
        self.inst_card.set_server(server)
        # 行2(打开目录 / 查看 Mod)已移除:行3 的「服务端管理」下拉里本就有
        # 「打开服务端目录」,「查看 Mod」走右侧服务端详情的 Mod 页。
        self.import_btn.setText(t('服务端管理'))
        self.import_btn.setToolTip(t('启动入口 / 运行库 / 审核报告 / 导出'))
        self.import_btn.set_menu(self._server_manage_entries())
        self.config_btn.setText(t('导入服务端'))
        self.config_btn.set_menu(self._server_import_entries())
        has_server = server is not None
        self.import_btn.setEnabled(has_server)
        self.config_btn.setEnabled(True)
        self.launch_btn.setEnabled(has_server)
        self._update_server_launch_button()

    def _import_server(self, smart: bool = False):
        """选择服务端压缩包并交给服务端中心导入。"""
        import os
        start = ''
        try:
            from paths import GAME_DIR
            candidate = os.path.join(GAME_DIR, 'downloads')
            if os.path.isdir(candidate):
                start = candidate
        except Exception:
            pass
        path = pick_file(
            self._dialog_parent(), t('选择服务端压缩包'), start,
            t('压缩包 (*.zip *.tar.gz);;所有文件 (*)'))
        if not path:
            return
        if smart:
            self.smart_import_requested.emit(path)
            return
        self.server_center.scan_import(path)

    def _set_client_mode(self):
        self._server_mode = False
        self.login_card.set_player_mode()
        self.inst_card.set_client_mode(self.current_instance())
        # 行2 已移除(新建游戏 / 下载 Mod → 都在「下载新资源」页,教程会说明)。
        self.import_btn.setText(t('智能导入') if self._smart_import_enabled
                                else t("VERSION_HOME_IMPORT_MODPACK"))
        self.import_btn.setToolTip(
            t('智能识别客户端、服务端和作者资料；严格扫描仍然生效。')
            if self._smart_import_enabled else '')
        self.import_btn.set_menu([] if self._smart_import_enabled else self._client_import_entries())
        self.config_btn.setText(t("VERSION_HOME_ONE_CLICK").rstrip(" ▾▼"))
        self.config_btn.set_menu(self._client_config_entries())
        for button in (self.import_btn, self.config_btn):
            button.setEnabled(True)
        self._update_client_launch_target(self.current_instance())

    def _update_client_launch_target(self, inst):
        """Keep the primary action visibly tied to the selected instance."""
        name = (inst or {}).get("name") or (inst or {}).get("id", "")
        self.launch_btn.setText(t("VERSION_HOME_LAUNCH_GAME"))
        self.launch_btn.set_menu([], open_on_click=False, arrow="⋯")
        self.launch_btn.setToolTip(t('将启动：{v0}').format(v0=(name)) if name else t("VERSION_HOME_SELECT_INSTANCE_FIRST"))
        self.launch_btn.setEnabled(inst is not None)

    def set_smart_import_enabled(self, enabled):
        self._smart_import_enabled = bool(enabled)
        if not self._server_mode:
            self.import_btn.setText(t('智能导入') if enabled else t("VERSION_HOME_IMPORT_MODPACK"))
            self.import_btn.setToolTip(
                t('智能识别客户端、服务端和作者资料；严格扫描仍然生效。') if enabled else '')
            self.import_btn.set_menu([] if enabled else self._client_import_entries())

    def _on_server_selection_changed(self, server):
        if self.tabs.currentIndex() == self._server_tab_index:
            self._set_server_mode(server)

    def _update_server_launch_button(self):
        if not self._server_mode:
            return
        running = self.server_center.is_running()
        self.launch_btn.set_menu(
            [{"key": "force-stop", "label": t('强制结束服务端…')}] if running else [],
            open_on_click=False, arrow="⋯")
        self.launch_btn.setText(t('停止服务端') if running else t('启动服务端'))
        server = self.server_center.selected()
        self.launch_btn.setToolTip(
            (t('安全停止并保存世界') if running else
             ((server or {}).get('name') or t('请先选择一个服务端'))))

    def _run_left_action(self, slot):
        """左侧按钮动作(行2 已移除,现在只剩导入整合包走这里)。

        - third : 导入整合包(客户端)
        服务端的两个按钮都是下拉菜单,不需要在这里派发。
        """
        if self._server_mode:
            return
        if slot == 'third':
            self.import_modpack_requested.emit()

    def _on_primary_launch(self):
        if self._server_mode:
            if self.server_center.is_running():
                self.server_center.stop()
            else:
                self.server_center.launch()
            return
        inst = self.current_instance()
        if inst is not None:
            self.launch_requested.emit(inst)

    # ---------- 对外接口 ----------
    def refresh_login(self):
        """重新读取设置刷新登录卡片(昵称/头像)。"""
        self.login_card.refresh()

    def refresh_visual(self):
        """Refresh theme-dependent artwork without reloading account data."""
        self.login_card.refresh_visual()

    def set_current_instances(self, instances: list):
        """刷新实例数量(由 MainWindow.refresh_instances 调用)→ 更新「实例(共x个)」标签文本。"""
        self.library_view.sync_selection()
        self.set_instance_count(len(instances))
        self.server_center.refresh()

    def current_instance(self):
        """当前在「版本」列表里选中的实例 dict(没选返回 None)。"""
        item = self.instance_list.currentItem()
        if item is None:
            return None
        return item.data(Qt.ItemDataRole.UserRole)

    def _pin_instance(self, pos):
        """Capture the hovered instance, not whichever row is currently selected."""
        import os
        import paths
        if hasattr(self, "library_view"):
            item = self.library_view.item_at_global(pos)
        else:
            item = self.instance_list.itemAt(self.instance_list.viewport().mapFromGlobal(pos))
        inst = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        if not isinstance(inst, dict) or not inst.get("id"):
            return None
        directory = os.path.join(paths.GAME_DIR, "versions", inst["id"])
        return {"id": directory, "kind": "instance", "instance": inst["id"],
                "name": inst.get("name") or inst["id"], "directory": directory,
                "minecraft": inst.get("base") or inst["id"],
                "loader": inst.get("loader") or "vanilla"}

    # ---------- 内部逻辑 ----------
    def _on_selection_changed(self, current, _previous):
        """选中实例变化 → 更新「当前选择」卡片,并通知主窗口(显示/隐藏「实例详情」标签页)。"""
        inst = current.data(Qt.ItemDataRole.UserRole) if current is not None else None
        if not self._server_mode:
            self.inst_card.set_client_mode(inst)
            self._update_client_launch_target(inst)
        self.instance_selected.emit(inst)

    def _launch_current_via_key(self, item):
        """键盘导航:实例列表里按 Enter → 启动选中实例(遥控器式)。
        itemActivated 在回车/双击时触发。"""
        inst = item.data(Qt.ItemDataRole.UserRole)
        if inst is not None:
            self.launch_requested.emit(inst)

    def _manage_current(self):
        """「管理 ▾」→ 实例管理:打开当前选中实例的管理对话框。"""
        inst = self.current_instance()
        if inst is not None:
            self.open_instance_manager_requested.emit(inst)
        else:
            self.open_instance_manager_requested.emit(None)

    def _focus_version_tab(self):
        """「版本选择」:切到右列「版本」标签并聚焦列表。"""
        self.tabs.setCurrentIndex(0)
        self.library_view.setFocus()


def __getattr__(name):
    # Legacy QQuickWidget account wrapper; production pages use the shared QML scene.
    if name not in ("AccountSurface", "LoginCard"):
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_surface import QuickSurface

    class AccountSurface(AccountSurfaceController, QuickSurface):
        """Keep the standalone QuickSurface account wrapper; shared pages use the mixin."""

        changed = Signal()
        open_settings_requested = Signal()
        _avatar_ready = Signal(str, bytes)


    class LoginCard(AccountSurface):
        def __init__(self, parent=None):
            super().__init__("AccountCard.qml", {"labels": self.account_labels()}, parent)
            self.setObjectName("loginCard")
            self.setMinimumSize(160, 182)
            self.bind_account(self.rootObject())
    globals()["AccountSurface"] = AccountSurface
    globals()["LoginCard"] = LoginCard
    return globals()[name]
