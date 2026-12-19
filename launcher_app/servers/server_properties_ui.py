# -*- coding: utf-8 -*-
"""``server.properties`` 可视化编辑对话框。

设计取舍:

- **表单化而非纯文本**:纯文本一改就错(少空格、大小写、误删 level-name),所以按
  :mod:`server_properties` 的分组渲染控件——布尔给下拉、枚举给下拉、端口/数量给
  数字框,其余给单行输入。
- **危险项要显式确认**:改 ``level-name`` / ``level-type`` 可能导致「进服发现是
  个全新空世界」,这类键改动前弹一次确认。
- **未知键也列出来**:Minecraft 与 Mod 会写自己的键,直接隐藏会让用户以为启动器
  「吃掉了配置」。它们放在「其他(未知键)」里,同样可改。
- **只交改动**:对话框只返回用户真正动过的键,避免把表单里的全量值回写(那样会把
  服务端运行时写入的新键覆盖掉)。
"""
from __future__ import annotations

from launcher_app.core.i18n import t
from PySide6.QtCore import QEvent, QEventLoop, QObject, Qt, Signal

from launcher_app.servers import server_properties as sp
from launcher_app.servers import server_properties_io as sp_io


def _field(key, value, item):
    options = []
    selected = value
    if item.get('type') == sp.BOOL:
        selected = sp.normalise_bool(value)
        options = [(t('开启 (true)'), 'true'), (t('关闭 (false)'), 'false')]
    elif key in sp.ENUMS:
        selected = value.strip().casefold()
        options = [(option, option) for option in sorted(sp.ENUMS[key])]
    index = next((i for i, (_, option) in enumerate(options) if option == selected), -1)
    if options and index < 0:
        index = len(options)
        options.append((t('原值：{v0}').format(v0=value), value))
    return dict(key=key, value=value, label=('⚠ ' if item.get('danger') else '') + sp.label_for(key),
                secret=bool(item.get('secret')), integer=item.get('type') == sp.INT,
                options=[dict(label=label, value=v) for label, v in options],
                index=index, hint=t(item['hint']) if item.get('hint') else '')


def edit_server_properties(server_root: str, parent=None):
    """Open the editor and return only after the user saves or cancels."""
    if sp_io.server_running(server_root):
        return {'ok': False, 'changes': {}, 'message': '服务端正在运行，请先停止再修改配置。'}
    from launcher_app.ui.task_center import task_center_for
    import hashlib
    import os
    hub = task_center_for(parent)
    task_id = 'server-properties-' + hashlib.sha256(
        os.path.normcase(os.path.abspath(server_root)).encode('utf-8')).hexdigest()[:20]
    previous = None
    if hub and task_id in hub.tasks:
        previous = hub.tasks[task_id].page
        if isinstance(previous, ServerPropertiesDialog) and not previous._closing:
            hub.show_task(task_id)
            accepted = previous.exec()
            return {'ok': bool(accepted), 'changes': previous.changes,
                    'message': '已保存。' if accepted else '已取消，未做改动。'}
    dialog = ServerPropertiesDialog(server_root, parent, tabs=hub.tabs if hub else None)
    if parent is not None:
        dialogs = getattr(parent, '_server_properties_dialogs', [])
        dialogs.append(dialog)
        parent._server_properties_dialogs = dialogs
        dialog.finished.connect(lambda _code: dialogs.remove(dialog) if dialog in dialogs else None)
    if hub:
        hub.begin_task(t('server.properties · 可视化编辑'), task_id=task_id,
                       page=dialog, cancel=dialog.reject)
        hub.update_task(task_id, state='running', message=t('等待保存或取消。'))
        hub.show_task(task_id)
        if isinstance(previous, ServerPropertiesDialog):
            previous.deleteLater()
    accepted = dialog.exec()
    return {'ok': bool(accepted), 'changes': dialog.changes,
            'message': '已保存。' if accepted else '已取消，未做改动。'}


def __getattr__(name):
    if name != 'ServerPropertiesDialog':
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_surface import QuickSurface

    class ServerPropertiesDialog(QObject):
        """Server properties controller with embedded Quick and standalone hosts."""
        finished = Signal(int)

        def __init__(self, server_root: str, parent=None, tabs=None):
            super().__init__()
            self._owner_context = parent
            self._tabs = tabs
            self._standalone = tabs is None
            self._accepted = False
            self._closing = False
            self.server_root = server_root
            self.changes = {}
            self._pending = {}
            self._original = sp_io.read_values(server_root)
            groups = []
            for group in sp.GROUP_ORDER:
                fields = [_field(item['key'], self._original.get(item['key'], ''), item)
                          for item in sp.CATALOG if item['group'] == group and
                          (item['key'] in self._original or item.get('danger') or
                           item['key'] in ('server-port', 'motd', 'online-mode'))]
                if fields:
                    groups.append(dict(title=t(group), fields=fields))
            unknown = [_field(key, value, {}) for key, value in self._original.items()
                       if key not in sp.CATALOG_BY_KEY]
            if unknown:
                groups.append(dict(title=t('其他（文件里的未知键，原样保留并可直接编辑）'), fields=unknown))
            running = sp_io.server_running(server_root)
            properties = dict(groups=groups, writable=not running,
                status=t('⛔ 服务端正在运行：现在保存会被拒绝。请先停止服务端。') if running else t('✅ 可以保存。'),
                labels=dict(hint=t('改动保存前会先备份为 server.properties.bak；服务端运行时不允许直接改配置。'),
                            save=t('保存'), cancel=t('取消'), confirmSave=t('仍然保存')))
            if self._standalone:
                self._surface = QuickSurface('ServerProperties.qml', properties, None)
                self._surface.setWindowTitle(t('server.properties · 可视化编辑'))
                self._surface.resize(760, 640)
                self._surface.installEventFilter(self)
                self.finished.connect(self._surface.deleteLater)
                self.form = self._surface.rootObject()
            else:
                self._surface = tabs.host
                self.form = tabs.create_server_properties(properties)
            self.setParent(self._surface)
            self.form.edited.connect(self._edited)
            self.form.cancel.connect(self.reject)
            self.form.save.connect(self._on_save)
            self.form.confirmSave.connect(self._confirm_save)

        def rootObject(self):
            return self.form

        def findChild(self, *args):
            return self.form.findChild(*args)

        def property(self, name):
            return self.form.property(name)

        def setProperty(self, name, value):
            return self.form.setProperty(name, value)

        def window(self):
            return self._surface.window()

        def parentWidget(self):
            return self._surface.parentWidget()

        def isVisible(self):
            return self._surface.isVisible() if self._standalone else self.form.isVisible()

        def setVisible(self, visible):
            (self._surface if self._standalone else self.form).setVisible(visible)

        def show(self):
            self.setVisible(True)

        def hide(self):
            self.setVisible(False)

        def _hub(self):
            from launcher_app.ui.task_center import task_center_for
            return task_center_for(self)

        @staticmethod
        def _hide_task_details(hub):
            if hub.details is not None:
                hub.details.hide()
            else:
                dock = getattr(hub.owner, 'ai_dock', None)
                if dock is not None:
                    dock.hide()

        def exec(self):
            if self._closing:
                return int(self._accepted)
            loop = QEventLoop()
            self.finished.connect(loop.quit)
            self._surface.destroyed.connect(loop.quit)
            if self._standalone:
                self._surface.setWindowModality(Qt.WindowModality.ApplicationModal)
            self.show()
            loop.exec()
            return int(self._accepted)

        def eventFilter(self, watched, event):
            if self._standalone and watched is self._surface and event.type() == QEvent.Type.Close:
                event.accept()
                self.reject()
                return True
            return super().eventFilter(watched, event)

        def reject(self):
            if self._closing:
                return
            self._closing = True
            hub = self._hub()
            if not self._standalone and hub and getattr(self, '_status_task_id', None):
                hub.finish_task(self._status_task_id, 'cancelled', t('已取消，未做改动。'))
                self._hide_task_details(hub)
            else:
                self.hide()
            self.finished.emit(0)

        def close(self):
            self.reject()

        def accept(self):
            if self._closing:
                return
            self._accepted = True
            self._closing = True
            hub = self._hub()
            if not self._standalone and hub and getattr(self, '_status_task_id', None):
                hub.finish_task(self._status_task_id, 'completed', t('server.properties 已保存。'))
                self._hide_task_details(hub)
            else:
                self.hide()
            self.finished.emit(1)

        def _edited(self, key, value):
            if value == self._original.get(key, ''):
                self._pending.pop(key, None)
            else:
                self._pending[key] = value

        def _on_save(self):
            changes = dict(self._pending)
            if not changes:
                self.form.setProperty('status', t('没有任何改动。'))
                return
            dangerous = [key for key in changes if sp.is_dangerous(key)]
            if dangerous:
                names = '、'.join(sp.label_for(key) for key in dangerous)
                self._pending_dangerous_save = changes
                self.form.setProperty(
                    'confirmText',
                    t('以下改动可能让服务端起不来，或生成一个全新的空世界：\n\n{v0}\n\n确定要保存吗？').format(v0=(names)))
                self.form.setProperty('confirmPending', True)
                return
            self._apply_save(changes)

        def _confirm_save(self):
            changes = getattr(self, '_pending_dangerous_save', None)
            self._pending_dangerous_save = None
            self.form.setProperty('confirmPending', False)
            if changes:
                self._apply_save(changes)

        def _apply_save(self, changes):
            result = sp_io.apply_update(self.server_root, changes)
            self.form.setProperty('status', ('✅ ' if result['ok'] else '⛔ ') + result['message'])
            if result['ok']:
                self.changes = changes
                self.accept()
    globals()['ServerPropertiesDialog'] = ServerPropertiesDialog
    return ServerPropertiesDialog
