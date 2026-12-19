# -*- coding: utf-8 -*-
"""Shared settings page for archive antivirus checks and browser connection."""
from PySide6.QtCore import QObject, Signal
from launcher_app.ui.file_picker import pick_file

from launcher_app.core.background_tasks import BackgroundTask
from launcher_app.core.i18n import t


def security_settings_properties(settings):
    """Initial props for SecuritySettings.qml (Archive safety + Browser assistant)."""
    from launcher_app.features.browser_assistant import browser_settings_properties
    properties = browser_settings_properties(settings)
    labels = dict(properties.get("labels") or {})
    labels.update({
        "browserAssistant": t("浏览器助手"),
        "archiveSafety": t("整合包安全检查"),
        "defenderScan": t("原包下载完成后请求杀毒检查（优先 Defender）"),
        "defenderHint": t("只检测、不请求清除；Defender 不可用时尝试已安装的 ESET。无法自动检查时可手动扫描。"),
        "scanArchive": t("选择已有原包，用本机杀软检查…"),
        "scanning": t("正在请求本机杀软检查原包，不执行包内程序…"),
    })
    return {**properties, "labels": labels,
            "defenderScan": bool(settings.get("cloud_drive_defender_scan", True)),
            "scanRunning": False, "scanStatus": ""}


class SecuritySettingsController(QObject):
    """Controller for the combined Security settings page."""

    changed = Signal()

    def __init__(self, settings, root, host):
        super().__init__(host if isinstance(host, QObject) else None)
        self._settings = settings
        self.form = root
        self.host = host
        self.form.edited.connect(self.changed)
        self.form.scanRequested.connect(self.scan_archive)
        from launcher_app.features.browser_assistant import setup_browser_page
        setup_browser_page(self.form, host, settings)

    def rootObject(self):
        return self.form

    def scan_archive(self):
        if self.form.property("scanRunning"):
            return
        path = pick_file(
            self.host, t("选择要检查的原始整合包"), "", t("整合包 (*.zip *.mrpack)"))
        if not path:
            return
        from launcher_app.resources.antivirus import scan_available_archive
        self.form.setProperty("scanRunning", True)
        self.form.setProperty("scanStatus", t("正在请求本机杀软检查原包，不执行包内程序…"))
        task = BackgroundTask(lambda current: scan_available_archive(path), self.host)
        self._scan_task = task

        def done(result):
            message = result["message"]
            if result.get("report_path"):
                message += "\n本机扫描报告：" + result["report_path"]
            self.form.setProperty("scanStatus", message)
            from launcher_app.ui.optional_notices import antivirus_notice
            antivirus_notice(self.host, result)

        task.succeeded.connect(done)
        task.failed.connect(lambda _: self.form.setProperty(
            "scanStatus", t("扫描未完成，请检查系统杀软状态，不能认定文件已通过。")))
        task.finished.connect(lambda: self.form.setProperty("scanRunning", False))
        task.start()

    def values(self):
        return {"cloud_drive_defender_scan": bool(self.form.property("defenderScan"))}




def __getattr__(name):
    if name != 'SecuritySettingsForm':
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_surface import QuickSurface

    class SecuritySettingsForm(QuickSurface):
        """Standalone QuickSurface wrapper kept for tests/legacy callers."""

        changed = Signal()

        def __init__(self, settings, parent=None):
            self._settings = settings
            super().__init__("SecuritySettings.qml", security_settings_properties(settings), parent)
            self.form = self.rootObject()
            self._controller = SecuritySettingsController(settings, self.form, self)
            self._controller.changed.connect(self.changed)

        def rootObject(self):
            controller = getattr(self, "_controller", None)
            return controller.rootObject() if controller is not None else super().rootObject()

        def scan_archive(self):
            return self._controller.scan_archive()

        def values(self):
            return self._controller.values()
    globals()['SecuritySettingsForm'] = SecuritySettingsForm
    return SecuritySettingsForm
