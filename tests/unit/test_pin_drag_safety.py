"""Regression: right-click during pin drag must not freeze via orphan releases/menus."""
import unittest

from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication, QWidget

from launcher_app.ai.ai_context_pins import ContextPins
from launcher_app.ai.chat_view import ChatView


class _Ev:
    def __init__(self, typ, button=Qt.MouseButton.NoButton, buttons=Qt.MouseButton.NoButton):
        self._typ = typ
        self._btn = button
        self._btns = buttons

    def type(self):
        return self._typ

    def button(self):
        return self._btn

    def buttons(self):
        return self._btns

    def key(self):
        return Qt.Key.Key_Escape


class PinDragRightClickTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.dock = QWidget()
        self.dock.settings = {}
        self.pins = ContextPins(self.dock, ChatView(self.dock))

    def tearDown(self):
        self.pins.cancel()
        if self.pins.band is not None:
            self.pins.band.hide()
        self.dock.deleteLater()
        self.app.processEvents()

    def test_right_click_during_drag_cancels_and_swallows_pair(self):
        self.pins.active = True
        self.pins.origin = None
        other = self.dock

        press = _Ev(QEvent.Type.MouseButtonPress, Qt.MouseButton.RightButton)
        release = _Ev(QEvent.Type.MouseButtonRelease, Qt.MouseButton.RightButton)
        menu_ev = _Ev(QEvent.Type.ContextMenu)

        # Right press must be swallowed, cancel the drag, and record for pairing.
        self.assertTrue(self.pins.eventFilter(other, press))
        self.assertFalse(self.pins.active)
        # Matching release must ALSO be swallowed (never leak as an orphan release).
        self.assertTrue(self.pins.eventFilter(other, release))
        self.assertEqual(len(self.pins._swallowed_buttons), 0)

        # A subsequent genuine right-click AFTER the paired sequence is not swallowed.
        self.assertFalse(self.pins.eventFilter(other, release))

    def test_context_menu_event_suppressed_during_drag_and_timer_fallback(self):
        self.pins.active = True
        self.assertTrue(self.pins.eventFilter(self.dock, _Ev(QEvent.Type.ContextMenu)))
        self.assertFalse(self.pins.active)

        # Timeout fallback clears stale swallowed-button markers so future clicks work.
        self.pins.active = True
        self.pins.eventFilter(self.dock, _Ev(QEvent.Type.MouseButtonPress, Qt.MouseButton.RightButton))
        self.pins._clear_swallowed_buttons()
        self.assertEqual(len(self.pins._swallowed_buttons), 0)

    def test_lost_left_release_on_move_auto_cancels(self):
        self.pins.active = True
        move_no_buttons = _Ev(QEvent.Type.MouseMove, Qt.MouseButton.NoButton, Qt.MouseButton.NoButton)
        # Move with no buttons held means the left release was lost: cancel & pass through.
        self.assertFalse(self.pins.eventFilter(self.dock, move_no_buttons))
        self.assertFalse(self.pins.active)


if __name__ == "__main__":
    unittest.main()
