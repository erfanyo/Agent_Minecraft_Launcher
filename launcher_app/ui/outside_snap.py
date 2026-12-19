"""Keep a floating assistant alongside its owner in desktop coordinates."""
from PySide6.QtCore import QRect
from PySide6.QtGui import QGuiApplication


class OutsideSnap:
    def __init__(self, dock):
        self.dock = dock
        self.owner = dock.parentWidget()
        self.side = None
        self.offset = 0
        self.match_height = True
        self.applying = False

    def target(self, side, y, *, allow_resize=False, align=False):
        owner = self.owner.frameGeometry()
        frame = self.dock.frameGeometry()
        edge = owner.right() + 1 if side == "right" else owner.left()
        for screen in QGuiApplication.screens():
            area = screen.availableGeometry()
            available = area.right() + 1 - edge if side == "right" else edge - area.left()
            width = min(frame.width(), available) if allow_resize else frame.width()
            x = edge if side == "right" else edge - width
            min_width = max(self.dock.minimumWidth(), self.dock.minimumSizeHint().width(), 240)
            if width < frame.width() and width < min_width:
                continue
            border_height = frame.height() - self.dock.height()
            height = min(max(owner.height(), self.dock.minimumHeight() + border_height),
                         self.dock.maximumHeight() + border_height, area.height()) if align else frame.height()
            if width <= 0 or x < area.left() or x + width > area.right() + 1 or height > area.height():
                continue
            top = min(max(owner.top() if align else y, area.top()), area.bottom() + 1 - height)
            if top > owner.bottom() or top + height <= owner.top():
                continue
            return QRect(x, top, width, height)
        return None

    def attach(self, near_only=True):
        if self.owner is None or not self.dock.isFloating() or QGuiApplication.platformName().startswith("wayland"):
            return
        frame = self.dock.frameGeometry()
        owner = self.owner.frameGeometry()
        if near_only and (frame.bottom() < owner.top() or frame.top() > owner.bottom()):
            return
        distances = [(abs(frame.left() - owner.right() - 1), "right"),
                     (abs(frame.right() + 1 - owner.left()), "left")]
        for distance, side in sorted(distances):
            if near_only and distance > 24:
                break
            target = self.target(side, frame.top(), allow_resize=True, align=True)
            if target is not None:
                self.side = side
                self.match_height = True
                self.offset = target.top() - owner.top()
                self.apply_frame(target)
                return True
        return False

    def apply_frame(self, target):
        frame = self.dock.frameGeometry()
        if self.applying or target == frame:
            return
        client = self.dock.geometry()
        self.applying = True
        try:
            self.dock.setGeometry(QRect(target.topLeft() + (client.topLeft() - frame.topLeft()),
                                        target.size() - (frame.size() - client.size())))
        finally:
            self.applying = False

    def resized_by_user(self):
        if self.side and not self.applying and self.dock.isFloating():
            frame = self.dock.frameGeometry()
            owner = self.owner.frameGeometry()
            self.offset = frame.top() - owner.top()
            x = owner.right() + 1 if self.side == "right" else owner.left() - frame.width()
            frame.moveLeft(x)
            self.apply_frame(frame)

    def follow(self):
        if self.side and not self.applying and self.dock.isFloating() and self.dock.isVisible():
            target = self.target(self.side, self.owner.frameGeometry().top() + self.offset,
                                 align=self.match_height)
            if target is None:
                self.side = None
            else:
                self.apply_frame(target)
