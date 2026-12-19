"""Read and refresh the launcher changelog without blocking the dialog."""
import threading

from PySide6.QtCore import Signal, Slot

from launcher_app.core.changelog import changelog_rows, load_changelog
from launcher_app.core.i18n import t
from launcher_app.ui.workspace.quick_dialog import QuickDialog


class ChangelogDialog(QuickDialog):
    received = Signal(list)

    def __init__(self, parent=None):
        super().__init__(parent, "Changelog.qml", t("更新日志"), (720, 560), {
            "labels": {"title": t("更新日志"), "refresh": t("刷新"), "close": t("关闭")},
        })
        self.content.refresh.connect(self.reload)
        self.received.connect(self.render)
        self.reload()

    def reload(self):
        if self.content.property("loading"):
            return
        self.content.setProperty("statusText", t("正在从 GitHub 拉取更新日志…"))
        self.content.setProperty("loading", True)

        def fetch():
            try:
                entries = load_changelog()
            except Exception:
                entries = []
            try:
                self.received.emit(entries)
            except RuntimeError:
                pass

        threading.Thread(target=fetch, daemon=True).start()

    @Slot(list)
    def render(self, entries):
        self.content.setProperty("rows", changelog_rows(entries))
        self.content.setProperty("loading", False)
        self.content.setProperty("statusText", t("已加载 {v0} 条更新记录。").format(v0=len(entries)) if entries else
                                 t("暂时拉不到更新日志(网络或 GitHub 不可用),可稍后点「刷新」重试。"))
