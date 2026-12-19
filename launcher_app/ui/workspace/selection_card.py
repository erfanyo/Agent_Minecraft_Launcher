"""Selected client or server in the left launch column."""
from PySide6.QtCore import Signal
from launcher_app.core.i18n import t


class InstanceSettingsCardController:
    def _display(self, caption, title, details):
        view = self.rootObject()
        view.setProperty("caption", caption)
        view.setProperty("title", title)
        view.setProperty("details", details)
        self.setToolTip("\n".join(filter(None, (title, details))))

    def set_client_mode(self, inst):
        inst = inst or {}
        self._display(t("VERSION_HOME_CURRENT_SELECTION"),
                      inst.get("name") or inst.get("id") or t("VERSION_HOME_NO_INSTANCE_SELECTED"),
                      "  ·  ".join(str(v) for v in (inst.get("base"), inst.get("loader")) if v))

    def set_server(self, server):
        if not server:
            self._display(t("当前服务端"), t("请选择一个服务端"), "")
            return
        report = server.get("report") or {}
        details = t('{v0}\n{v1} · MC {v2}\n入口：{v3}').format(
            v0="", v1=report.get("loader", "unknown"), v2=report.get("minecraftVersion") or "版本待确认",
            v3=server.get("launchJar") or "自动识别启动入口").strip().replace("\n", "  ·  ")
        self._display(t("当前服务端"), server.get("name") or server.get("id", "?"), details)




def __getattr__(name):
    # Legacy QQuickWidget selection card; the shared QML scene owns this UI now.
    if name != "InstanceSettingsCard":
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from .quick_surface import QuickSurface

    class InstanceSettingsCard(InstanceSettingsCardController, QuickSurface):
        clicked = Signal()

        def __init__(self, parent=None):
            super().__init__("SelectionCard.qml", {}, parent)
            self.setMinimumHeight(86)
            self.setMaximumHeight(110)
            self.rootObject().inspect.connect(self.clicked.emit)
            self.set_client_mode(None)
    globals()["InstanceSettingsCard"] = InstanceSettingsCard
    return InstanceSettingsCard
