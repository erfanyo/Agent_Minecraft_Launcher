"""One Quick scene for task tabs and progress pages, with support for supplied widget pages."""
from PySide6.QtCore import QObject, Qt, Signal, QPoint, QRect

from launcher_app.core.i18n import t


class TaskPages:
    def _bind_pages(self, form, host):
        self.form = form
        self.host = host
        self.pages = []
        self.titles = []
        self.current = None
        self.form.selectTab.connect(self._select_index)
        self.form.closeTab.connect(self.tabCloseRequested)

    @staticmethod
    def _prepare_logs(page):
        """Attach the native incremental search controller to every Quick log."""
        from launcher_app.servers.server_log_view import ServerLog
        forms = [page] if page.objectName() == 'quickLog' else []
        forms.extend(page.findChildren(QObject, 'quickLog'))
        for form in forms:
            maximum_lines = max(1, int(form.property('maximumLines') or 2000))
            form.setProperty('labels', dict(
                search=t('搜索日志关键词'), previous=t('上一个'),
                next=t('下一个'), clear=t('清除')))
            controller = ServerLog(form, body_name='taskLog', maximum_lines=maximum_lines)
            form.setProperty('searchController', controller)
        return page

    def create_progress(self, cancellable):
        self.form.createProgress(t("取消任务"), t("正在处理…"), cancellable)
        return self._prepare_logs(self.form.property("createdProgress"))

    def create_download(self, labels):
        self.form.createDownload(labels)
        return self._prepare_logs(self.form.property("createdDownload"))

    def create_recovery(self, location):
        self.form.createRecovery(location, t("整合包导入未完成；关闭窗口不会清除此提醒。"),
                                 t("补齐文件并重试"), t("手动忽略此提醒"))
        return self.form.property("createdRecovery")

    def create_log(self, maximum_lines=20000):
        self.form.createLog(maximum_lines)
        return self._prepare_logs(self.form.property("createdLog"))

    def create_server_conversion(self, properties):
        self.form.createServerConversion(properties)
        return self.form.property("createdServerConversion")

    def create_pack_export(self, properties):
        self.form.createPackExport(properties)
        return self.form.property("createdPackExport")

    def create_missing_files(self, properties):
        self.form.createMissingFiles(properties)
        return self.form.property("createdMissingFiles")

    def create_smart_import(self, properties):
        self.form.createSmartImport(properties)
        return self.form.property("createdSmartImport")

    def create_server_properties(self, properties):
        self.form.createServerProperties(properties)
        return self.form.property("createdServerProperties")

    def _select_index(self, index):
        if 0 <= index < len(self.pages):
            self.setCurrentWidget(self.pages[index])

    def _sync(self):
        self.form.setProperty("titles", list(self.titles))
        self.form.setProperty("activeIndex", self.indexOf(self.current))

    def addTab(self, page, title):
        if getattr(page, "isWidgetType", lambda: False)():
            self._add_widget(page)
        self.pages.append(page)
        self.titles.append(title)
        page.setVisible(False)
        if self.current is None:
            self.setCurrentWidget(page)
        self._sync()

    def removeTab(self, index):
        if not 0 <= index < len(self.pages):
            return
        page = self.pages.pop(index)
        self.titles.pop(index)
        page.setVisible(False)
        if getattr(page, "isWidgetType", lambda: False)():
            self._remove_widget(page)
        if self.current is page:
            self.current = None
            if self.pages:
                self.setCurrentWidget(self.pages[min(index, len(self.pages) - 1)])
        self._sync()

    def setTabText(self, index, title):
        if self.titles[index] != title:
            self.titles[index] = title
            self._sync()

    def tabText(self, index):
        return self.titles[index] if 0 <= index < len(self.titles) else ""

    def count(self):
        return len(self.pages)

    def indexOf(self, page):
        return self.pages.index(page) if page in self.pages else -1

    def widget(self, index):
        return self.pages[index] if 0 <= index < len(self.pages) else None

    def setCurrentWidget(self, page):
        index = self.indexOf(page)
        if index < 0 or self.current is page:
            return
        if self.current is not None:
            self.current.setVisible(False)
        self.current = page
        self.form.setProperty("activeIndex", index)
        self._show_page(page)

class EmbeddedTaskTabs(QObject, TaskPages):
    tabCloseRequested = Signal(int)

    def __init__(self, workspace, widget_host=None):
        super().__init__(workspace)
        self.workspace = workspace
        self.widget_host = widget_host
        self._bind_pages(workspace.rootObject().findChild(QObject, "embeddedTasks"), self)
        self.form.setProperty("closeLabel", t("关闭"))
        workspace.rootObject().pageBoundsChanged.connect(self.place_widget)

    def _add_widget(self, page):
        host = self.widget_host or self.workspace
        flags = Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
        if getattr(host, "isWidgetType", lambda: False)():
            page.setParent(host, flags)
        else:
            page.setParent(None, flags)
        page.winId()
        page.windowHandle().setTransientParent(host)

    def _remove_widget(self, page):
        pass  # Closed pages remain owned by the workspace for reopening.

    def _show_page(self, page):
        if getattr(page, "isWidgetType", lambda: False)():
            self.place_widget()
        else:
            page.setVisible(True)

    def place_widget(self):
        if getattr(self.current, "isWidgetType", lambda: False)():
            bounds = self.workspace.rootObject().property("pageBounds").toRect()
            bounds.setTop(bounds.top() + self.form.property("headerHeight"))
            host = self.widget_host or self.workspace
            if getattr(host, "isWidgetType", lambda: False)():
                self.current.setGeometry(bounds)
            else:
                top_left = self.workspace.mapToGlobal(QPoint(bounds.x(), bounds.y()))
                self.current.setGeometry(QRect(top_left, bounds.size()))
            self.current.setVisible(self.workspace.rootObject().property("showTasks"))


def __getattr__(name):
    if name != 'TaskTabs':
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_window import QuickWindow

    class TaskTabs(QuickWindow, TaskPages):
        tabCloseRequested = Signal(int)

        def __init__(self, parent=None, *, closable=True):
            super().__init__("TaskWorkspace.qml", {"closeLabel": t("关闭"), "closable": closable}, parent)
            self._bind_pages(self.rootObject(), self)

        def _add_widget(self, page):
            flags = Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
            if getattr(self.host, "isWidgetType", lambda: False)():
                page.setParent(self.host, flags)
            else:
                page.setParent(None, flags)
            page.winId()
            page.windowHandle().setTransientParent(self.host)

        def _remove_widget(self, page):
            page.hide()

        def _show_page(self, page):
            page.setVisible(True)
    globals()['TaskTabs'] = TaskTabs
    return TaskTabs
