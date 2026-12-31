# -*- coding: utf-8 -*-
"""
引导式教程:窗口内 spotlight 遮罩 + 箭头 + 说明气泡 + 上一步/下一步/跳过。

**模块化**:步骤数据 = {route, arrow, text}(见 GuideDriver.DEMO/最终放 tutorial_steps)。
框架只按数据把"遮罩/箭头/气泡"画到目标控件上;UI 改了只改 route(见 ui_route.py)。
"""
from launcher_app.core.i18n import t
from PySide6.QtCore import QEvent, QRect, QRectF, Qt, QTimer, Signal, QObject
from PySide6.QtGui import QGuiApplication

import launcher_app.ui.ui_route as ui_route


class GuideDriver(QObject):
    """引导式教程驱动:按步骤列表逐个"指向某控件+说明"。"""

    finished = Signal()

    def __init__(self, main_window, steps):
        super().__init__()
        self.main = main_window
        self.steps = steps or []
        self.idx = 0
        self.overlay = None
        self._target = None

    def start(self):
        if not self.steps:
            return
        self.idx = 0
        self._show()

    def _focus_rect(self, step, target):
        """Return a host-local rectangle, avoiding Wayland global positions."""
        host = target.window()

        def mapped(widget, rect=None):
            if rect is None:
                if hasattr(widget, "rect"):
                    rect = widget.rect()
                else:
                    rect = QRect(0, 0, getattr(widget, "width", lambda: 0)(),
                                 getattr(widget, "height", lambda: 0)())
            return QRect(widget.mapTo(host, rect.topLeft()), rect.size())

        def _mappable(w):
            return w is not None and (getattr(w, "isWidgetType", lambda: False)() or hasattr(w, "mapToGlobal"))

        tabs = getattr(self.main, "main_tabs", None)
        tab_name = step.get("focus_main_tab")
        menu_index = step.get("focus_resource_menu")
        nav = None
        if tab_name and tabs is not None:
            nav = getattr(tabs, "navigation", None)
            menu_index = next((i for i in range(tabs.count()) if tabs.tabText(i) == tab_name), None)
            if nav is None and menu_index is not None:
                return mapped(tabs.tabBar(), tabs.tabBar().tabRect(menu_index))
        elif menu_index is not None:
            nav = getattr(getattr(self.main, "resource_center", None), "menu", None)
        if nav is not None and menu_index is not None:
            menu_root = nav.rootObject() if hasattr(nav, "rootObject") else nav
            rect = menu_root.boundsFor(menu_index).toAlignedRect()
            if rect.isValid():
                menu_widget = nav if getattr(nav, "isWidgetType", lambda: False)() else None
                if menu_widget is None:
                    menu_widget = getattr(getattr(self.main, "resource_center", None), "surface", None)
                if _mappable(menu_widget):
                    return mapped(menu_widget, rect)
        item_name = step.get('focus_tree_item') or step.get('focus_download_item')
        if item_name and hasattr(target, "guide_rect"):
            widget = target if getattr(target, "isWidgetType", lambda: False)() else getattr(target, "guide_widget", None)
            if not _mappable(widget):
                widget = getattr(getattr(self.main, "resource_center", None), "surface", None)
            if _mappable(widget):
                return mapped(widget, target.guide_rect(item_name))
        if item_name and callable(getattr(target, "topLevelItemCount", None)):
            for index in range(target.topLevelItemCount()):
                root = target.topLevelItem(index)
                if root.text(0).split()[0] == item_name:
                    item = root
                else:
                    item = next((root.child(j) for j in range(root.childCount())
                                 if isinstance(root.child(j).data(0, Qt.ItemDataRole.UserRole), dict)
                                 and root.child(j).data(0, Qt.ItemDataRole.UserRole).get('id') == item_name), None)
                if item is None:
                    continue
                if item is not root:
                    root.setExpanded(True)
                target.scrollToItem(item)
                QGuiApplication.processEvents()
                rect = target.visualItemRect(item)
                if rect.isValid() and rect.height() > 0:
                    return mapped(target.viewport(), rect)
        return mapped(target)

    def _show(self):
        if self.idx < 0 or self.idx >= len(self.steps):
            self.finish()
            return
        st = self.steps[self.idx]
        target, top = ui_route.resolve(self.main, st.get("route", []))
        if target is None:
            # 定位不到:跳过该步
            self.idx += 1
            self._show()
            return
        if self.overlay is None or self.overlay._host is not top:
            if self.overlay is not None:
                self.overlay._host.removeEventFilter(self)
                self.overlay.close()
                self.overlay.deleteLater()
            self.overlay = GuideOverlay(top)
            top.installEventFilter(self)
        self.overlay.on_next = self.next
        self.overlay.on_prev = self.prev
        self.overlay.on_skip = self.finish
        self.overlay.show()
        self.overlay.raise_()
        # 目标常位于刚切到的页(如 DownloadTab 内部 stack / 资源浏览器)或其下控件;
        # 先处理布局事件,确保几何已就位,否则遮罩会框到旧位置/隐藏页上(对齐偏移)。
        QGuiApplication.processEvents()
        TOP = self.overlay
        # 目标控件全局矩形 → 遮罩坐标
        self._target = target
        grect = self._focus_rect(st, target)
        TOP.show_step(grect, st.get("arrow", "below"), st.get("text", ""),
                      first=(self.idx == 0),
                      last=(self.idx == len(self.steps) - 1))

        # 目标窗口移动/改尺寸时,让遮罩跟随
        self._sync_geom()

    def eventFilter(self, obj, event):
        if self.overlay is not None and obj is self.overlay._host and event.type() == QEvent.Type.Resize:
            self._sync_geom()
            QTimer.singleShot(0, self, self._refit_target)
        return False

    def _refit_target(self):
        if self.overlay is not None and self._target is not None:
            from shiboken6 import isValid
            try:
                valid = isValid(self._target)
            except TypeError:
                valid = True
            if valid:
                rect = self._focus_rect(self.steps[self.idx], self._target)
                self.overlay._target_rect = rect
                self.overlay.rootObject().setProperty("target", QRectF(rect))

    def _sync_geom(self):
        if self.overlay is not None:
            self.overlay.setGeometry(self.overlay._host.rect())
            self.overlay.update()

    def next(self):
        self.idx += 1
        self._show()

    def refresh_current_target(self):
        """Refocus a row when an asynchronous version manifest arrives."""
        if self.overlay is not None and 0 <= self.idx < len(self.steps):
            if self.steps[self.idx].get('focus_tree_item'):
                self._show()

    def prev(self):
        self.idx -= 1
        self._show()

    def finish(self):
        if self.overlay is not None:
            self.overlay._host.removeEventFilter(self)
            self.overlay.close()
            self.overlay.deleteLater()
            self.overlay = None
        self.finished.emit()


def __getattr__(name):
    if name != 'GuideOverlay':
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_window import QuickWindow

    class GuideOverlay(QuickWindow):
        def __init__(self, host_window, parent=None):
            super().__init__("GuideSpotlight.qml", dict(labels=dict(skip=t("跳过"), prev=t("上一步"),
                             next=t("下一步"), finish=t("完成"))), host_window)
            self.setAttribute(Qt.WidgetAttribute.WA_AlwaysStackOnTop)
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            self._host = host_window
            self._target_rect = QRect()
            self.on_next = self.on_prev = self.on_skip = None
            form = self.rootObject()
            form.advance.connect(lambda: self.on_next and self.on_next())
            form.previous.connect(lambda: self.on_prev and self.on_prev())
            form.skip.connect(lambda: self.on_skip and self.on_skip())
            self.setGeometry(host_window.rect())

        def show_step(self, target_local_rect, arrow, text, first, last):
            self._target_rect = QRect(target_local_rect)
            form = self.rootObject()
            for key, value in dict(target=QRectF(self._target_rect), above=arrow == "above",
                                   message=text, first=first, last=last).items():
                form.setProperty(key, value)
            self.setFocus()
    globals()['GuideOverlay'] = GuideOverlay
    return GuideOverlay
