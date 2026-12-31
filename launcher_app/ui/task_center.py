"""GUI task presentation API. Work stays in its existing worker/controller.

begin_task/update_task/finish_task describe state; register_page supplies details;
request_confirmation queues an asynchronous choice without blocking the window.
All methods are called on the Qt GUI thread. See docs/task-center.md.
"""
from launcher_app.core.i18n import t
from collections import deque
from dataclasses import dataclass
import uuid

from PySide6.QtCore import QObject, Signal, QEvent, QEventLoop
from launcher_app.ui.dialog_buttons import StandardButton
from PySide6.QtGui import QGuiApplication, QWindow


@dataclass
class TaskState:
    id: str
    title: str
    state: str = 'running'
    message: str = ''
    done: int = 0
    total: int = 0
    cancel: object = None
    page: object = None
    view: object = None


class TaskCenter(QObject):
    changed = Signal()
    notice = Signal(str, bool)
    update_requested = Signal(str, object)

    def __init__(self, ball, parent=None, *, tabs=None, show_details=None):
        super().__init__(parent)
        self.ball = ball
        self.owner = ball.window()
        self.tasks = {}
        self._requests = deque()
        self._answering = False
        # 独立模式才创建原生 Quick 浮窗；嵌入聊天工作区时由 show_details 接管。
        self.details = None
        if tabs is None:
            from launcher_app.ui.task_detail_window import FloatingTaskWindow
            self.details = FloatingTaskWindow('任务与状态', self.owner)
            self.details.resize(760, 560)
            self.details.setObjectName('task_center_window')
            self.tabs = self.details.tabs
        else:
            self.tabs = tabs
        self.tabs.setObjectName('task_center_tabs')
        self.tabs.tabCloseRequested.connect(self._close_tab)
        if show_details is not None:
            self.show_details = show_details
        elif self.details is not None:
            self.show_details = lambda: self.details.present(self.ball)
        else:
            self.show_details = lambda: None
        from launcher_app.ui.task_confirmation_window import QuickConfirmationWindow
        self.card = QuickConfirmationWindow('等待确认', self.owner)
        self.card.setObjectName('task_confirmation_window')
        self.card.resize(440, 240)
        self.form = self.card.form
        self.question = self.card
        self.form.chosen.connect(self._choose_index)
        self.form.dismiss.connect(lambda: self.card.collapse(self.ball))
        self.card.hidden.connect(self._card_hidden)
        self.changed.connect(self._refresh)
        self.update_requested.connect(self._apply_report)
        QGuiApplication.instance()._amcl_task_center = self
        QGuiApplication.instance().installEventFilter(self)
        QGuiApplication.instance().aboutToQuit.connect(self.shutdown)

    def eventFilter(self, obj, event):
        if obj is self.owner and (event.type() == QEvent.Type.Hide or
                (event.type() == QEvent.Type.WindowStateChange and self.owner.isMinimized())):
            # Stop in-flight geometry animations as well as hiding the windows.
            # Pending work/questions remain available through the ball on restore.
            self.card.hide()
            if self.details is not None:
                self.details.hide()
        # Clicking back into the launcher collapses the card to its waiting
        # ball instead of leaving an inaccessible tool window behind it.
        if (event.type() == QEvent.Type.MouseButtonPress and self.card.isVisible()
                and (getattr(obj, "isWidgetType", lambda: False)() or isinstance(obj, QWindow))
                and obj is not self.ball
                and (obj.window() if hasattr(obj, "window") else obj) is not self.card):
            self.card.collapse(self.ball)
        return super().eventFilter(obj, event)

    def _card_hidden(self):
        self.ball.show()
        self.ball.raise_()

    def begin_task(self, title, *, task_id=None, page=None, cancel=None):
        task_id = task_id or uuid.uuid4().hex
        if task_id not in self.tasks:
            record = self.tasks[task_id] = TaskState(task_id, title, cancel=cancel)
            if page is None:
                page = self.tabs.create_progress(cancel is not None)
                record.view = page
                record.view.cancel.connect(lambda: self.cancel_task(task_id))
            self.register_page(task_id, page)
        else:
            record = self.tasks[task_id]
            record.title, record.cancel, record.state = title, cancel, 'running'
            record.message = ''
            record.done = record.total = 0
            if record.view is not None:
                record.view.setProperty("status", t("正在处理…"))
                self._sync_progress(record)
            if page is not None:
                self.register_page(task_id, page)
            elif self.tabs.indexOf(record.page) < 0:
                self.register_page(task_id, record.page)
        self.changed.emit()
        self.notice.emit(title, False)
        return task_id

    def register_page(self, task_id, page):
        record = self.tasks[task_id]
        if record.page is not None:
            index = self.tabs.indexOf(record.page)
            if page is record.page and index >= 0:
                self.tabs.setTabText(index, record.title)
                return
            self.tabs.removeTab(index)
            if page is not record.page:
                if record.page is record.view:
                    record.view.deleteLater()
                record.view = None
        page._status_task_id = task_id
        record.page = page
        self.tabs.addTab(page, record.title)

    def _close_tab(self, index):
        page = self.tabs.widget(index)
        if page is None:
            return
        # Retain the page/controller: closing presentation must not cancel work.
        self.tabs.removeTab(index)
        if self.tabs.count() == 0 and self.details is not None:
            self.details.collapse(self.ball)

    def update_task(self, task_id, *, message=None, done=None, total=None, state=None):
        record = self.tasks.get(task_id)
        if record is None:
            return
        previous = record.state, record.message
        if message is not None:
            from launcher_app.core.log_privacy import redact_text
            record.message = redact_text(message, getattr(self.parent(), 'settings', None))
            if record.view:
                record.view.setProperty("status", record.message)
                record.view.appendLog(record.message)
        if done is not None:
            record.done = max(0, int(done))
        if total is not None:
            record.total = max(0, int(total))
        if state is not None:
            record.state = state
        self._sync_progress(record)
        self.changed.emit()
        if (record.state, record.message) != previous:
            detail = record.message if message else self._state_label(record.state)
            self.notice.emit(f'{record.title} · {detail}', record.state in ('failed', 'incomplete'))

    @staticmethod
    def _sync_progress(record):
        if record.view is None:
            return
        running = record.state == "running"
        value = min(1000, record.done * 1000 // record.total) if record.total else 0
        record.view.setProperty("progress", 1000 if record.state == "completed" else value)
        record.view.setProperty("busy", running and not record.total)
        record.view.setProperty("cancellable", running and record.cancel is not None)

    def report(self, task_id, **fields):
        """Thread-safe status/progress submission for workers and plugins."""
        self.update_requested.emit(task_id, fields)

    def _apply_report(self, task_id, fields):
        self.update_task(task_id, **fields)

    def finish_task(self, task_id, state='completed', message=None):
        self.update_task(task_id, state=state, message=message)

    def cancel_task(self, task_id):
        record = self.tasks.get(task_id)
        if record and record.cancel:
            record.cancel()

    def attach_background(self, task, task_id, *, finish=True):
        task.status.connect(lambda message: self.update_task(task_id, message=message))
        task.progress.connect(lambda done, total: self.update_task(task_id, done=done, total=total))
        task.failed.connect(lambda error: self.finish_task(task_id, 'failed', error))
        task.cancelled_signal.connect(lambda: self.finish_task(task_id, 'cancelled', '任务已取消'))
        if finish:
            task.succeeded.connect(lambda _: self.finish_task(task_id))
        self.update_task(task_id, state='running', done=0, total=0)

    def request_confirmation(self, task_id, title, question, choices, callback):
        """choices: [(button text, value)]. callback(None) on application shutdown."""
        if task_id not in self.tasks:
            self.begin_task(title, task_id=task_id)
        self._requests.append((task_id, title, question, choices, callback))
        self.changed.emit()
        if len(self._requests) == 1 and not self._answering:
            self._present_question()

    def cancel_confirmation(self, task_id):
        matches = [request for request in self._requests if request[0] == task_id]
        if not matches:
            return False
        self._requests = deque(request for request in self._requests if request[0] != task_id)
        self.card.hide()
        for request in matches:
            request[4](None)
        self.changed.emit()
        if self._requests:
            self._present_question()
        return True

    def _present_question(self):
        if not self._requests:
            return
        task_id, title, question, choices, _ = self._requests[0]
        self.card.header.setText(t('{v0} · 待确认 {v1} 项').format(v0=(title), v1=(len(self._requests))))
        self.form.reset(question, [label for label, _ in choices])
        self.card.present(self.ball)
        if self.details is not None:
            self.details.hide()
        self.ball.show()
        self.ball.raise_()

    def _choose_index(self, index):
        if self._requests:
            choices = self._requests[0][3]
            if 0 <= index < len(choices):
                self._answer(choices[index][1])

    def _answer(self, value):
        if not self._requests or self._answering:
            return
        self._answering = True
        request = self._requests.popleft()
        # Disable old buttons before invoking a continuation that may queue another request.
        self.form.setProperty("active", False)
        self.card.hide()
        try:
            request[4](value)
        finally:
            self._answering = False
            self.changed.emit()
            if self._requests:
                self._present_question()

    @property
    def has_pending_confirmation(self):
        return bool(self._requests)

    @property
    def has_incomplete_import(self):
        return any(record.state == 'incomplete' for record in self.tasks.values())

    def restore_pages(self):
        for record in self.tasks.values():
            visible = record.state in ('running', 'incomplete', 'failed') or record.id == 'launcher-log'
            if visible and self.tabs.indexOf(record.page) < 0:
                self.register_page(record.id, record.page)

    def present(self):
        windows = [self.card] + ([self.details] if self.details is not None else [])
        for window in windows:
            if window._collapsing:
                window.present(self.ball)
                return
        if any(window.isVisible() for window in windows):
            for window in windows:
                window.collapse(self.ball)
            return
        if self._requests:
            self._present_question()
        else:
            self.restore_pages()
            self.show_details()

    def show_task(self, task_id):
        self.card.hide()
        record = self.tasks.get(task_id)
        if record:
            if self.tabs.indexOf(record.page) < 0:
                self.register_page(task_id, record.page)
            self.tabs.setCurrentWidget(record.page)
        self.show_details()

    @staticmethod
    def _state_label(state):
        labels = {'completed': t('完成'), 'failed': t('失败'), 'incomplete': t('导入未完成'),
                  'cancelled': t('已取消'), 'running': t('进行中'), 'idle': t('就绪')}
        return labels.get(state, state)

    def _refresh(self):
        waiting = {request[0] for request in self._requests}
        for record in self.tasks.values():
            state = '待确认' if record.id in waiting else self._state_label(record.state)
            index = self.tabs.indexOf(record.page)
            if index >= 0:
                self.tabs.setTabText(index, f'{record.title} · {state}')
        active = sum(record.state == 'running' and record.id not in waiting for record in self.tasks.values())
        failed = any(record.state == 'failed' for record in self.tasks.values())
        self.ball.set_persistent_failure(any(record.state == 'incomplete' for record in self.tasks.values()))
        if not active and not waiting:
            if failed:
                self.ball.set_failed()
            elif any(record.state == 'completed' for record in self.tasks.values()):
                self.ball.set_completed()
            else:
                self.ball.set_waiting()
        if self._requests and self.card.isVisible():
            self.card.header.setText(t('{v0} · 待确认 {v1} 项').format(v0=(self._requests[0][1]), v1=(len(self._requests))))
        self.ball.set_task_summary(active, len(self._requests), failed)
        if self.ball._persistent_failure:
            self.ball.setToolTip(t('整合包导入未完成，点击继续补齐或手动忽略'))

    def shutdown(self):
        requests = list(self._requests)
        self._requests.clear()
        self.card.hide()
        if self.details is not None:
            self.details.hide()
        for request in requests:
            request[4](None)


def task_center_for(widget=None):
    app = QGuiApplication.instance()
    return getattr(app, '_amcl_task_center', None) if app else None


def task_choice(parent, title, text, choices):
    """GUI-thread compatibility bridge for task confirmations with several choices.

    choices contains (label, value) pairs; dismissing the prompt returns None.
    """
    center = task_center_for(parent)
    from launcher_app.ui.ui_notifications import notifications_enabled
    if center is None or not notifications_enabled():
        from launcher_app.ui.confirmation import modal_choice
        index, _ = modal_choice(parent, title, text, [label for label, _ in choices])
        return choices[index][1] if index >= 0 else None
    import hashlib
    key = hashlib.sha256((type(parent).__name__ + ':' + title).encode()).hexdigest()[:20]
    task_id = center.begin_task(title, task_id='prompt-' + key)
    loop = QEventLoop()
    answer = [None]
    def done(value):
        answer[0] = value
        center.finish_task(task_id, 'cancelled' if value is None else 'completed')
        loop.quit()
    center.request_confirmation(task_id, title, text, choices, done)
    loop.exec()
    return answer[0]


def task_question(parent, title, text, buttons=None, default=None, *, yes_text='确认', no_text='取消'):
    """Compatibility bridge for existing GUI-thread Yes/No callers.

    New flows should use request_confirmation callbacks directly. The local
    Qt event loop keeps the main window responsive for legacy synchronous code.
    """
    center = task_center_for(parent)
    from launcher_app.ui.ui_notifications import notifications_enabled
    if center is None or not notifications_enabled():
        from launcher_app.ui.confirmation import modal_question
        return modal_question(parent, title, text, buttons, default, yes_text=yes_text, no_text=no_text)
    owner = parent
    task_id = None
    while owner is not None:
        task_id = getattr(owner, '_status_task_id', None)
        if task_id:
            break
        owner = owner.parentWidget()
    standalone = not task_id
    if not task_id:
        import hashlib
        key = hashlib.sha256((type(parent).__name__ + ':' + title).encode()).hexdigest()[:20]
        task_id = center.begin_task(title, task_id='prompt-' + key)
    loop = QEventLoop()
    answer = [StandardButton.No]
    def done(value):
        answer[0] = StandardButton.Yes if value else StandardButton.No
        if standalone:
            center.finish_task(task_id, 'completed' if value else 'cancelled')
        loop.quit()
    center.request_confirmation(task_id, title, text, [(yes_text, True), (no_text, False)], done)
    loop.exec()
    return answer[0]
