"""Directional focus across Qt Quick arrow-target items."""
from PySide6.QtCore import QEvent, QObject, QPointF, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickWindow

DIRECTIONS = {Qt.Key_Left: (-1, 0), Qt.Key_Right: (1, 0),
              Qt.Key_Up: (0, -1), Qt.Key_Down: (0, 1)}
ENTER = (Qt.Key_Return, Qt.Key_Enter)


def quick_targets(widget):
    root = widget.rootObject()
    pending = [root] if root else []
    while pending:
        item = pending.pop()
        if not item.isVisible() or not item.isEnabled():
            continue
        if item.property('arrowTarget') and item.width() > 0 and item.height() > 0:
            center = item.mapToScene(QPointF(item.width()/2, item.height()/2)).toPoint()
            if widget.rect().contains(center):
                yield item, widget.mapToGlobal(center)
        pending.extend(reversed(item.childItems()))


class GlobalNav(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        QGuiApplication.instance().installEventFilter(self)

    def move(self, window, widget, quick, key):
        choices = list(quick_targets(window))
        if not choices:
            return False
        center = widget.mapToGlobal(widget.rect().center())
        if quick:
            center = widget.mapToGlobal(quick.mapToScene(QPointF(quick.width()/2, quick.height()/2)).toPoint())
        dx, dy = DIRECTIONS[key]
        ranked = []
        for item, point in choices:
            if item is quick:
                continue
            x, y = point.x()-center.x(), point.y()-center.y()
            forward, across = x*dx + y*dy, abs(x*dy - y*dx)
            if forward > 1:
                ranked.append((forward + 3*across + across*across/forward, item))
        if ranked:
            item = min(ranked, key=lambda value: value[0])[1]
        elif widget is window:
            item = choices[0][0]
        else:
            return False
        item.forceActiveFocus(Qt.TabFocusReason)
        return True

    def eventFilter(self, obj, event):
        kind = event.type()
        if not isinstance(obj, QQuickWindow) or not hasattr(obj, "rootObject"):
            return False
        if kind != QEvent.KeyPress or obj is not self.window:
            return False
        if QGuiApplication.focusWindow() not in (None, obj):
            return False
        if event.modifiers() & ~Qt.KeypadModifier:
            return False
        key = event.key()
        if key not in DIRECTIONS and key not in ENTER:
            return False
        quick = obj.activeFocusItem()
        while quick and not quick.property('arrowTarget'):
            quick = quick.parentItem()
        if quick and quick.property('arrowPopupOpen'):
            return False
        if key in ENTER:
            return False
        if quick and quick.property('arrowGrid') and quick.moveArrow(key):
            return True
        if quick and hasattr(quick, 'stepArrow') and quick.stepArrow(key):
            return True
        return self.move(obj, obj, quick, key)


def install_global_nav(window):
    return GlobalNav(window)
