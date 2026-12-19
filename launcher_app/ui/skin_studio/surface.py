"""Painted items sharing the skin studio's Qt Quick scene."""
from PySide6.QtCore import Qt
from PySide6.QtQuick import QQuickPaintedItem


class SkinSurface(QQuickPaintedItem):
    def __init__(self):
        super().__init__()
        self.setKeepMouseGrab(True)
        self.setAcceptedMouseButtons(Qt.LeftButton | Qt.RightButton)

    def mount(self, slot):
        self.setParentItem(slot)
        self.setParent(slot)
        self.setSize(slot.size())
        slot.widthChanged.connect(self.resize_to_slot)
        slot.heightChanged.connect(self.resize_to_slot)

    def resize_to_slot(self):
        self.setSize(self.parentItem().size())

    def paint(self, painter):
        self.draw(painter)
