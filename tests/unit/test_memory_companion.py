"""Companion positioning and Quick controls must never resize the main window."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtCore import QObject, QRect, QEvent, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QMainWindow, QLabel, QPushButton, QCheckBox, QDockWidget
from PySide6.QtQuick import QQuickView

import launcher_app.ui.memory_launch_card as memory
from launcher_app.ui.ui_anim import set_animations_enabled


class _StatusAction(QObject):
    triggered = Signal()

    def setToolTip(self, _text):
        pass

    def setText(self, _text):
        pass

    def isVisible(self):
        return True


class _TitleBar(QObject):
    def add_status_action(self, _label):
        return _StatusAction(self)

    def remove_status_action(self, _action):
        pass


class MemoryCompanionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        set_animations_enabled(False)

    def setUp(self):
        self.owner = QMainWindow()
        self.owner.title_bar = _TitleBar(self.owner)
        self.owner.screen = lambda: SimpleNamespace(availableGeometry=lambda: QRect(0, 0, 1400, 1000))
        self.owner.setGeometry(100, 100, 700, 400)
        self.owner.show()
        self.app.processEvents()
        self.panel = memory.MemoryCompanion(self.owner)
        self.panel.setWidget(QLabel('内存摘要'))

    def tearDown(self):
        self.panel.hide()
        if not self.panel._disposed:
            self.panel.deleteLater()
        self.app.sendPostedEvents(self.panel, QEvent.Type.DeferredDelete)
        self.owner.close()
        self.owner.deleteLater()
        self.app.sendPostedEvents(self.owner, QEvent.Type.DeferredDelete)

    def test_attached_window_preserves_owner_and_follows_movement(self):
        before = self.owner.geometry()
        self.panel.sync_attachment()
        self.assertTrue(self.panel.isWindow())
        self.assertTrue(self.panel.isVisible())
        self.assertEqual(self.owner.geometry(), before)
        self.assertEqual(self.panel.y(), self.owner.frameGeometry().bottom() + 6)
        self.owner.move(200, 150)
        self.app.processEvents()
        self.assertEqual(self.panel.y(), self.owner.frameGeometry().bottom() + 6)
        self.assertEqual(self.panel.x(), self.owner.frameGeometry().left())

    def test_insufficient_space_requires_explicit_reopen(self):
        self.owner.move(100, 850)
        self.panel.sync_attachment()
        self.app.processEvents()
        self.assertFalse(self.panel.isVisible())
        self.assertTrue(self.panel.status_button.isVisible())
        self.panel.reopen()
        self.assertTrue(self.panel.isVisible())
        self.assertTrue(self.panel.detached)
        self.assertTrue(QRect(0, 0, 1400, 1000).contains(self.panel.geometry()))
        self.panel.move(20, 20)
        self.panel.sync_attachment()
        self.assertEqual(self.panel.pos().x(), 20)

    def test_user_collapse_and_minimize_keep_reopen_available(self):
        self.panel.sync_attachment()
        self.panel.collapse()
        self.panel.sync_attachment()
        self.assertFalse(self.panel.isVisible())
        self.panel.reopen()
        self.assertTrue(self.panel.isVisible())
        self.owner.showMinimized()
        self.app.processEvents()
        self.assertFalse(self.panel.isVisible())
        self.owner.showNormal()
        self.app.processEvents()
        self.assertTrue(self.panel.isVisible())

    def test_wayland_requires_user_to_open_independent_window(self):
        with patch.object(QGuiApplication, 'platformName', return_value='wayland'):
            self.panel.sync_attachment()
            self.assertFalse(self.panel.isVisible())
            self.panel.reopen()
            self.assertTrue(self.panel.isVisible())
            self.assertTrue(self.panel.detached)

    def test_quick_header_expands_details_and_collapses_window(self):
        self.assertIsInstance(self.panel.form, QQuickView)
        root = self.panel.form.rootObject()
        self.panel.sync_attachment()
        collapsed_height = self.panel.form.height()
        self.assertFalse(root.property('expanded'))
        root.findChild(QObject, 'memoryExpandButton').click()
        self.app.processEvents()
        self.assertTrue(root.property('expanded'))
        self.assertGreater(self.panel.form.height(), collapsed_height)
        root.findChild(QObject, 'memoryExpandButton').click()
        self.app.processEvents()
        self.assertFalse(root.property('expanded'))
        self.assertEqual(self.panel.form.height(), collapsed_height)
        root.findChild(QObject, 'memoryCollapseButton').click()
        self.assertTrue(self.panel.collapsed)
        self.assertFalse(self.panel.isVisible())

    def test_advice_launches_without_dock_and_hides_inactive_ai(self):
        self.panel.deleteLater()
        self.app.sendPostedEvents(self.panel, QEvent.Type.DeferredDelete)
        self.owner.ai_dock = SimpleNamespace(_local_engine=None)
        plan = SimpleNamespace(command=['-Xmx8G'], instance_id='test', game_dir='.')
        calls = []
        with patch('settings.load_settings', return_value={}), \
                patch('settings.update_setting') as write_setting, \
                patch.object(memory, 'snapshot', return_value=(16 * memory.GIB, memory.GIB)), \
                patch.object(memory, 'automatic_budget', return_value={'gb': 4, 'desired_gb': 8}), \
                patch.object(memory, 'history_peak', return_value=0), \
                patch.object(memory, 'enabled_mod_count', return_value=0), \
                patch.object(memory, 'pressure', return_value=2):
            self.assertTrue(memory.offer_memory_actions(self.owner, plan, {}, lambda *args: calls.append(args)))
            self.panel = self.owner._memory_launch_card
            self.app.processEvents()
            self.assertEqual(len(calls), 1)
            self.assertFalse(self.owner.findChildren(QDockWidget))
            self.assertFalse(self.panel.findChildren(QPushButton))
            self.assertFalse(self.panel.findChildren(QCheckBox))
            self.assertFalse(self.panel.findChildren(QLabel))
            root = self.panel.form.rootObject()
            self.assertFalse(root.property('stopAiVisible'))
            self.assertIn('游戏实际占用', root.property('usageText'))
            self.assertEqual(root.property('reliefVisible'), os.name == 'nt')
            self.assertEqual(root.property('exitVisible'), os.name == 'nt')
            self.owner.game_process = SimpleNamespace(pid=os.getpid(), poll=lambda: None)
            memory.pressure.return_value = 0
            with patch.object(memory.time, 'monotonic', return_value=10) as clock:
                root.actionRequested.emit('refresh')
                clock.return_value = 41
                root.actionRequested.emit('refresh')
            self.assertTrue(self.panel.collapsed)
            self.panel.reopen()
            root.actionRequested.emit('refresh')
            self.assertTrue(self.panel.isVisible(), 'manual reopen must override stable auto-collapse')

            exit_check = root.findChild(QObject, 'memoryExitCheck')
            exit_check.click()
            self.assertTrue(root.property('exitChecked'))
            exit_timer = self.owner._memory_launch_controller.exit_timer
            self.assertIsNotNone(exit_timer)
            self.assertTrue(exit_timer.isActive())
            exit_check.click()
            self.assertFalse(root.property('exitChecked'))
            self.assertFalse(exit_timer.isActive())

            self.owner.game_process.poll = lambda: 0
            root.actionRequested.emit('refresh')
            self.assertTrue(self.panel.collapsed)
            self.panel.reopen()
            root.actionRequested.emit('refresh')
            self.assertTrue(self.panel.isVisible(), 'ended-game details must remain reviewable')
            for _ in range(65):
                root.actionRequested.emit('refresh')
            self.assertEqual(len(root.property('samples')), 60)

            root.findChild(QObject, 'memoryIgnoreCheck').click()
            self.assertTrue(root.property('ignoreChecked'))
            root.actionRequested.emit('dismiss')
            write_setting.assert_called_once_with('ignore_memory_launch_advice', True)
            self.assertIsNone(self.owner._memory_launch_controller.card)

    def test_relief_disables_quick_actions_until_completion(self):
        self.panel.deleteLater()
        self.app.sendPostedEvents(self.panel, QEvent.Type.DeferredDelete)
        self.owner.ai_dock = SimpleNamespace(_local_engine=None)
        plan = SimpleNamespace(command=['-Xmx8G'], instance_id='test', game_dir='.')

        class FakeTask(QObject):
            succeeded = Signal(object)
            failed = Signal(str)
            cancelled_signal = Signal()

            def __init__(self, *args):
                super().__init__()
                self.started = False

            def start(self):
                self.started = True

        with patch('settings.load_settings', return_value={}), \
                patch.object(memory, 'snapshot', return_value=(16 * memory.GIB, memory.GIB)), \
                patch.object(memory, 'automatic_budget', return_value={'gb': 4, 'desired_gb': 8}), \
                patch.object(memory, 'history_peak', return_value=0), \
                patch.object(memory, 'enabled_mod_count', return_value=0), \
                patch.object(memory, 'pressure', return_value=2), \
                patch('launcher_app.core.background_tasks.BackgroundTask', FakeTask):
            memory.offer_memory_actions(self.owner, plan, {}, lambda *args: None)
            self.panel = self.owner._memory_launch_card
            root = self.panel.form.rootObject()
            root.actionRequested.emit('relief')
            task = self.panel._task
            self.assertTrue(task.started)
            self.assertFalse(root.property('controlsEnabled'))
            self.assertIn('等待管理员授权', root.property('summaryText'))
            task.succeeded.emit(True)
            self.assertTrue(root.property('controlsEnabled'))
            self.assertIn('已尝试整理内存', root.property('detailText'))


if __name__ == '__main__':
    unittest.main()
