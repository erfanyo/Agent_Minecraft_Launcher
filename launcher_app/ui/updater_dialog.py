# -*- coding: utf-8 -*-
"""
「检查更新」对话框(从 main.py 拆分而来):AMCL 启动器 + bridge-mod 的更新检查。

**为什么拆**:main.py 原 2000+ 行,MainWindow 高度耦合 self 状态难以整体拆分;
本模块是其中**完全自包含**的独立 UI——只依赖 updater / paths / bridge_mod_dist /
i18n / Qt,不引用 MainWindow 或 AI 核心,故抽出独立成模块,降低 main.py 体积、提升可维护性。

被 main.py 经 `from updater_dialog import UpdateDialog` 复用。
"""
import os
import sys
import threading

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QGuiApplication
from launcher_app.ui.workspace.quick_dialog import QuickDialog

import launcher_app.core.updater as updater
import paths
from launcher_app.core.bridge_mod_dist import BRIDGE_MOD_VERSION
from launcher_app.core.i18n import t


class _UpdateSignals(QObject):
    checked = Signal()        # 版本检查完成(主线程刷新界面)
    progress = Signal(int, int)
    downloaded = Signal()
    failed = Signal(str)


class UpdateDialog(QuickDialog):
    """检查更新:AMCL 启动器 + bridge-mod(从 GitHub Releases 拉取)"""

    def __init__(self, parent=None):
        super().__init__(parent, "Updater.qml", t("CHECK_FOR_UPDATES_ALT"), (540, 350), {
            "labels": {"launcher": t("AMCL_LAUNCHER"), "bridge": t("BRIDGE_MOD"),
                       "release": t("OPEN_RELEASE_PAGE"), "close": t("CLOSE"), "ok": t("确定")},
            "launcherStatus": t("AMCL 启动器: 正在检查..."), "bridgeStatus": t("bridge-mod: 正在检查..."),
            "downloadText": t("DOWNLOAD_UPDATE"),
        })
        self.sig = _UpdateSignals()
        self.sig.checked.connect(self._refresh)
        self.sig.progress.connect(self._on_progress)
        self.sig.downloaded.connect(self._on_downloaded)
        self.sig.failed.connect(self._on_failed)
        self.result = {"launcher": None, "bridge": None, "error": ""}
        self._pending_update_bat = ""

        self.content.download.connect(self._do_launcher_update)
        self.content.releasePage.connect(lambda: QDesktopServices.openUrl(QUrl(updater.RELEASES_API)))
        self.content.applyUpdate.connect(self._apply_update)
        threading.Thread(target=self._check, daemon=True).start()

    def _check(self):
        try:
            self.result["launcher"] = updater.check_launcher_update()
            self.result["bridge"] = updater.check_bridge_mod_update()
        except Exception as e:
            self.result["error"] = str(e)
        self.sig.checked.emit()

    def _refresh(self):
        err = self.result.get("error")
        if err:
            self.content.setProperty("launcherStatus", t('检查失败: {v0}').format(v0=(err[:120])))
            self.content.setProperty("bridgeStatus", "—")
            return
        # AMCL
        upd = self.result.get("launcher")
        cur = updater.VERSION
        if upd:
            new_ver = upd["version"]
            if updater.parse_version(new_ver) <= updater.parse_version(cur):
                self.content.setProperty("launcherStatus", t('AMCL 启动器: 已是最新 (v{v0}) ✅').format(v0=(cur)))
            else:
                self.content.setProperty("launcherStatus",
                    t('AMCL 启动器: 当前 v{v0} → 发现新版本 {v1}').format(v0=(cur), v1=(new_ver)))
                self.content.setProperty("available", True)
        else:
            self.content.setProperty("launcherStatus",
                t('AMCL 启动器: 当前 v{v0}(未能获取最新版本,请检查网络)').format(v0=(cur)))
        # bridge-mod
        br = self.result.get("bridge")
        if br:
            self.content.setProperty("bridgeStatus",
                t('bridge-mod: 本地 {v0} → GitHub {v1}').format(v0=(BRIDGE_MOD_VERSION), v1=(br['version'])))
            self.content.setProperty("hasBridge", True)
        else:
            self.content.setProperty("bridgeStatus",
                t('bridge-mod: 本地 {v0}(未能获取最新版本)').format(v0=(BRIDGE_MOD_VERSION)))

    def _do_launcher_update(self):
        info = self.result.get("launcher")
        if not info or self.content.property("busy"):
            return
        self.content.setProperty("busy", True)
        self.content.setProperty("downloadText", t('下载中 0%'))
        exe_path = (sys.executable if getattr(sys, "frozen", False)
                    else os.path.join(paths.BASE_DIR, updater.LAUNCHER_ASSET))
        update_dir = os.path.join(paths.BASE_DIR, "AMCL", "update")
        new_exe = os.path.join(update_dir, updater.LAUNCHER_ASSET)
        threading.Thread(target=self._download_and_apply,
                         args=(info["url"], new_exe, exe_path),
                         daemon=True).start()

    def _download_and_apply(self, url, new_exe, exe_path):
        try:
            expected_size = int((self.result.get("launcher") or {}).get("size") or 0)
            updater.download_to(url, new_exe, progress_callback=self.sig.progress.emit,
                                expected_size=expected_size)
            bat = os.path.join(os.path.dirname(new_exe), "update.bat")
            updater.make_update_bat(exe_path, new_exe, bat, current_pid=os.getpid())
            self._pending_update_bat = bat
            self.sig.downloaded.emit()
        except Exception as e:
            self.sig.failed.emit(str(e))

    def _on_progress(self, done, total):
        pct = int(done * 100 / total) if total else 0
        self.content.setProperty("downloadText", t('下载中 {v0}%').format(v0=(pct)))

    def _on_downloaded(self):
        self.content.setProperty("ready", True)
        self.content.setProperty("message", t("UPDATE_DOWNLOADED_THE_APP_WILL_RESTART"))

    def _apply_update(self):
        if not self.content.property("ready"):
            return
        self.content.setProperty("ready", False)
        try:
            updater.run_update_bat(self._pending_update_bat)
        except Exception as e:
            self._on_failed(str(e))
            return
        QTimer.singleShot(300, QGuiApplication.instance().quit)

    def _on_failed(self, msg):
        self.content.setProperty("busy", False)
        self.content.setProperty("downloadText", t("DOWNLOAD_UPDATE"))
        self.content.setProperty("message", t("UPDATE_FAILED") + " · " + t('下载/替换失败:{v0}').format(v0=msg[:200]))
