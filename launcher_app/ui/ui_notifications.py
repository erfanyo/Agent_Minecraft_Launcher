"""Explicit notification routing: task notices, inline feedback, local choices."""
from launcher_app.core.i18n import t
from PySide6.QtCore import QEvent, QEventLoop, QTimer, QPoint
from PySide6.QtGui import QCursor, QGuiApplication
from launcher_app.ui.dialog_buttons import StandardButton


def _is_widget(value):
    return bool(getattr(value, "isWidgetType", lambda: False)())


def notifications_enabled():
    from settings import load_settings
    return bool(load_settings().get('ui_task_notifications', True))


def _owner_task(parent):
    from launcher_app.ui.task_center import task_center_for
    hub = task_center_for(parent)
    owner = parent
    while owner is not None:
        task_id = getattr(owner, '_status_task_id', None)
        if hub and task_id in hub.tasks:
            return hub, task_id
        owner = owner.parentWidget()
    return hub, None


def task_notice(parent, title, message, *, error=False):
    """Record a task outcome without forcing a blocking acknowledgement."""
    hub, task_id = _owner_task(parent)
    if hub is None or not notifications_enabled():
        from launcher_app.ui.confirmation import modal_choice
        return modal_choice(parent, title, str(message), [t("关闭")])
    if task_id is None:
        import hashlib
        task_id = 'notice-' + hashlib.sha256((type(parent).__name__ + title).encode()).hexdigest()[:20]
        hub.begin_task(title, task_id=task_id)
    hub.finish_task(task_id, 'failed' if error else 'completed', f'{title}\n{message}')
    record = hub.tasks[task_id]
    label = getattr(record.page, 'progress_label', None)
    if label is not None:
        label.setText(f'{title}：{message}')
    hub.ball.show()
    hub.ball.raise_()


def task_warning(parent, title, message):
    return task_notice(parent, title, message, error=True)


def _local_card(parent, title, message, labels, anchor):
    from launcher_app.ui.workspace.quick_surface import QuickSurface
    root = parent.window()
    card = QuickSurface("Confirmation.qml", dict(heading=title, message=str(message), choices=labels), root)
    card.resize(min(420, root.width()), min(200, root.height()))
    origin = root.mapFromGlobal(QCursor.pos())
    anchor = anchor or QGuiApplication.focusObject()
    if anchor and anchor.window() is root:
        origin = anchor.mapTo(root, QPoint(0, anchor.height() + 4))
        if origin.y() + card.height() > root.height():
            origin.setY(anchor.mapTo(root, QPoint()).y() - card.height() - 4)
    card.move(max(0, min(origin.x(), root.width() - card.width())),
              max(0, min(origin.y(), root.height() - card.height())))
    return card


def inline_notice(parent, title, message, *, anchor=None, kind='information'):
    """Show validation feedback at the edit/action location, with no event loop."""
    root = parent.window()
    message = str(message)
    if not _is_widget(root) and hasattr(root, "show_inline_notice"):
        if root.show_inline_notice(message, kind):
            return None
    previous = getattr(root, '_inline_notification', None)
    if previous is not None:
        previous.hide()
        previous.deleteLater()
        root._inline_notification = None
    from launcher_app.ui.task_center import task_center_for
    if task_center_for(parent) is None or not notifications_enabled():
        from launcher_app.ui.confirmation import modal_choice
        modal_choice(parent, title, str(message), [t("关闭")])
        return None
    prompt = _local_card(parent, title, message, [t("关闭")], anchor)
    prompt.setObjectName("local_notification")
    root._inline_notification = prompt
    prompt.rootObject().chosen.connect(lambda _: prompt.hide())
    prompt.rootObject().dismiss.connect(prompt.hide)
    prompt.show()
    prompt.raise_()
    timer = QTimer(prompt)
    timer.setSingleShot(True)
    timer.timeout.connect(prompt.hide)
    timer.start(8000)
    return prompt


def inline_warning(parent, title, message):
    return inline_notice(parent, title, message, kind='warning')


def action_question(parent, title, message, buttons=None, default=None, *,
                    anchor=None, yes_text='确认', no_text='取消', kind='question'):
    """Immediate Yes/No confirmation next to the action; never enters task hub."""
    root = parent.window() if hasattr(parent, "window") else None
    if root is not None and not _is_widget(root):
        from launcher_app.ui.confirmation import modal_question
        return modal_question(parent, title, message, buttons or
                              (StandardButton.Yes | StandardButton.No),
                              default, yes_text=yes_text, no_text=no_text)
    from launcher_app.ui.task_center import task_center_for
    supported = StandardButton.Yes | StandardButton.No
    if (task_center_for(parent) is None or not notifications_enabled()
            or buttons is not None and buttons != supported):
        from launcher_app.ui.confirmation import modal_question
        return modal_question(parent, title, message, buttons or supported, default,
                              yes_text=yes_text, no_text=no_text)
    prompt = _local_card(parent, title, message, [yes_text, no_text], anchor)
    prompt.setObjectName("local_action_confirmation")
    loop = QEventLoop()
    answer = [False]
    def chosen(index):
        answer[0] = index == 0
        loop.quit()
    from PySide6.QtCore import QObject
    class DismissFilter(QObject):
        def eventFilter(self, obj, event):
            if event.type() == QEvent.Type.MouseButtonPress and _is_widget(obj):
                if obj is not prompt and not prompt.isAncestorOf(obj):
                    loop.quit()
            if obj is root and event.type() in (QEvent.Type.Hide, QEvent.Type.Close):
                loop.quit()
            return False
    guard = DismissFilter()
    app = QGuiApplication.instance()
    app.installEventFilter(guard)
    prompt.rootObject().chosen.connect(chosen)
    prompt.rootObject().dismiss.connect(loop.quit)
    prompt.destroyed.connect(loop.quit)
    parent.destroyed.connect(loop.quit)
    prompt.show()
    prompt.raise_()
    prompt.setFocus()
    prompt.rootObject().forceActiveFocus()
    try:
        loop.exec()
    finally:
        app.removeEventFilter(guard)
        loop.deleteLater()
        from shiboken6 import isValid
        if isValid(prompt):
            prompt.hide()
            prompt.deleteLater()
    return StandardButton.Yes if answer[0] else StandardButton.No
