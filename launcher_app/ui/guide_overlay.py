# -*- coding: utf-8 -*-
"""
引导式教程:窗口内 spotlight 遮罩 + 箭头 + 说明气泡 + 上一步/下一步/跳过。

**模块化**:步骤数据 = {route, arrow, text}(见 GuideDriver.DEMO/最终放 tutorial_steps)。
框架只按数据把"遮罩/箭头/气泡"画到目标控件上;UI 改了只改 route(见 ui_route.py)。
"""
from launcher_app.core.i18n import t
from PySide6.QtCore import QEvent, QPointF, QRect, QRectF, Qt, QTimer, Signal, QObject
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
        """Return a host-local rectangle for both QWidget and QQuickItem targets."""
        host = target.window() if hasattr(target, "window") else self.main
        if host is None:
            host = self.main

        def mapped(widget, rect=None):
            if widget is None:
                return QRect(0, 0, 80, 40)
            if rect is None:
                if hasattr(widget, "rect"):
                    rect = widget.rect()
                else:
                    w = widget.width() if hasattr(widget, "width") else 0
                    h = widget.height() if hasattr(widget, "height") else 0
                    rect = QRect(0, 0, w, h)
            if hasattr(widget, "mapTo"):
                return QRect(widget.mapTo(host, rect.topLeft()), rect.size())
            if hasattr(widget, "mapToItem"):
                host_item = host.contentItem() if hasattr(host, "contentItem") else host
                pt = widget.mapToItem(host_item, QPointF(rect.topLeft())).toPoint()
                return QRect(pt, rect.size())
            return QRect(rect)

        def _mappable(w):
            return w is not None and (hasattr(w, "mapTo") or hasattr(w, "mapToItem"))

        tabs = getattr(self.main, "main_tabs", None)
        tab_name = step.get("focus_main_tab")
        menu_index = step.get("focus_resource_menu")
        nav = None
        if tab_name and tabs is not None:
            nav = getattr(tabs, "navigation", None)
            menu_index = next((i for i in range(tabs.count()) if tabs.tabText(i) == tab_name), None)
            if nav is None and menu_index is not None and hasattr(tabs, "tabBar"):
                return mapped(tabs.tabBar(), tabs.tabBar().tabRect(menu_index))
        elif menu_index is not None:
            nav = getattr(getattr(self.main, "resource_center", None), "menu", None)
        if nav is not None and menu_index is not None and hasattr(nav, "rootObject"):
            menu_root = nav.rootObject() if hasattr(nav, "rootObject") else nav
            if menu_root is not None and hasattr(menu_root, "boundsFor"):
                rect = menu_root.boundsFor(menu_index).toAlignedRect()
                if rect.isValid() and _mappable(menu_root):
                    return mapped(menu_root, rect)
        item_name = step.get('focus_tree_item') or step.get('focus_download_item')
        if item_name and hasattr(target, "guide_rect"):
            rect = QRect(target.guide_rect(item_name))
            # guide_rect already returns scene coordinates inside this host window.
            if rect.width() > 0 and rect.height() > 0:
                return rect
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
        src = target if _mappable(target) else (target.rootObject() if hasattr(target, "rootObject") else target)
        out = mapped(src)
        if out.width() <= 0 or out.height() <= 0:
            return QRect(out.x(), out.y(), max(80, out.width()), max(36, out.height()))
        return out

    def _show(self):
        if self.idx < 0 or self.idx >= len(self.steps):
            self.finish()
            return
        st = self.steps[self.idx]
        target, top = ui_route.resolve(self.main, st.get("route", []))
        if target is None or top is None:
            # 定位不到:跳过该步
            self.idx += 1
            self._show()
            return
        if self.overlay is None or self.overlay._host != top:
            if self.overlay is not None:
                self.overlay._host.removeEventFilter(self)
                self.overlay.close()
                self.overlay.deleteLater()
            self.overlay = self._create_overlay(top)
            if top is not None and hasattr(top, "installEventFilter"):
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

    def _create_overlay(self, top):
        from PySide6.QtWidgets import QWidget
        if top is not None and isinstance(top, QWidget):
            from launcher_app.ui.guide_overlay import GuideOverlay as WidgetOverlay
            return WidgetOverlay(top)
        return _SceneGuideOverlay(top)

    def _sync_geom(self):
        if self.overlay is not None:
            host = self.overlay._host
            if hasattr(host, "contentItem"):
                item = host.contentItem()
                w = int(item.property("width") or host.width())
                h = int(item.property("height") or host.height())
                self.overlay.setGeometry(QRect(0, 0, w, h))
            else:
                self.overlay.setGeometry(host.rect())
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


class _SceneGuideOverlay:
    """GuideSpotlight hosted directly inside a QML window's scene graph."""

    def __init__(self, host_window):
        self._host = host_window
        self._host_root = host_window.contentItem()
        self.on_next = self.on_prev = self.on_skip = None
        self._target_rect = QRect()
        from PySide6.QtCore import QUrl
        from PySide6.QtQml import QQmlComponent
        from launcher_app.ui.workspace.quick_theme import QML_DIR, theme

        qapp = QGuiApplication.instance()
        engine = getattr(qapp, "_workspace_engine", None)
        self._engine = engine or self._new_engine(qapp)
        self._comp = QQmlComponent(self._engine, QUrl.fromLocalFile(str(QML_DIR / "GuideSpotlight.qml")))
        self._item = self._comp.createWithInitialProperties({
            "colors": theme(),
            "labels": dict(skip=t("跳过"), prev=t("上一步"),
                           next=t("下一步"), finish=t("完成")),
        })
        if self._item is None:
            raise RuntimeError(f"GuideSpotlight.qml 加载失败: {self._comp.errorString()}")
        self._item.setParentItem(self._host_root)
        self._item.setProperty("x", 0)
        self._item.setProperty("y", 0)
        self._item.setProperty("z", 100000)
        self._item.setProperty("visible", False)
        self._item.advance.connect(lambda: self.on_next and self.on_next())
        self._item.previous.connect(lambda: self.on_prev and self.on_prev())
        self._item.skip.connect(lambda: self.on_skip and self.on_skip())
        self._item.setProperty("width", int(self._host_root.property("width") or host_window.width()))
        self._item.setProperty("height", int(self._host_root.property("height") or host_window.height()))

    @staticmethod
    def _new_engine(qapp):
        from PySide6.QtQml import QQmlEngine
        return QQmlEngine(qapp)

    def rootObject(self):
        return self._item

    def show(self):
        self._item.setProperty("visible", True)

    def close(self):
        if self._item is not None:
            self._item.setProperty("visible", False)

    def raise_(self):
        if self._item is not None:
            self._item.setProperty("z", 100000)

    def update(self):
        if self._item is not None:
            self._item.update()

    def setGeometry(self, rect):
        self._item.setProperty("x", 0)
        self._item.setProperty("y", 0)
        self._item.setProperty("width", int(rect.width()))
        self._item.setProperty("height", int(rect.height()))

    def show_step(self, target_local_rect, arrow, text, first, last):
        self._target_rect = QRect(target_local_rect)
        form = self._item
        for key, value in dict(target=QRectF(self._target_rect), above=arrow == "above",
                               message=text, first=first, last=last).items():
            form.setProperty(key, value)
        self._item.forceActiveFocus()

    def deleteLater(self):
        if self._item is not None:
            self._item.setProperty("visible", False)
            self._item.deleteLater()
            self._item = None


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
