"""Optional GUI for smart import; the deterministic core remains headless."""
from launcher_app.ui.quick_progress import ProgressWindow
from launcher_app.ui.confirmation import modal_choice
from launcher_app.core.i18n import t
from pathlib import Path

from PySide6.QtCore import QEvent, QEventLoop, QObject, Qt, QTimer, Signal
from launcher_app.ui.file_picker import pick_file, pick_folder

from launcher_app.core.background_tasks import BackgroundTask
from launcher_app.ui.smart_import import ai_author_prompt, execute_import_plan, scan_import_source
from launcher_app.ui.ui_notifications import inline_notice, inline_warning
import paths


_KIND_NAMES = {'client': '安装客户端', 'server': '安装服务端', 'docs': '导入附加资料',
               'unknown': '类型待确认'}


def _report_text(report):
    lines = [f"来源：{report['sourceName']}",
             f"内容：{len(report['files'])} 个文件，约 {report['expandedBytes'] / 1024**2:.1f} MiB", '',
             '检测结果']
    for item in report.get('components', []):
        environment = []
        if item.get('minecraftVersion'):
            environment.append('MC ' + item['minecraftVersion'])
        if item.get('loader'):
            environment.append(str(item['loader']))
        lines.extend([
            f"• {_KIND_NAMES.get(item['type'], item['type'])} · 置信度 {item['confidence']:.0%}",
            f"  根目录：{item.get('root') or '(包根部)'}" + (f" · {' / '.join(environment)}" if environment else ''),
            f"  依据：{'、'.join(item.get('evidence') or ['无'])}",
        ])
    materials = report.get('authorMaterials') or []
    if materials:
        lines.extend(['', f'作者资料（{len(materials)} 项）'])
        for item in materials[:20]:
            note = '可读取文本' if item['kind'] == 'text' else '只登记，暂不自动解析'
            lines.append(f"• {item['path']} · {note}")
        if len(materials) > 20:
            lines.append(f'• 另有 {len(materials) - 20} 项…')
    lines.extend(['', '风险与限制'])
    lines.extend('• ' + value for value in (report.get('risks') or ['未发现额外风险']))
    lines.append('• 所有脚本均不会执行；AI 不参与目录映射与安装决策。')
    return '\n'.join(lines)


class SmartImportPreview(QObject):
    """Import selection controller with embedded Quick and standalone hosts."""
    finished = Signal(int)
    accepted = Signal(dict)

    def __init__(self, report, ai_callback=None, parent=None, tabs=None):
        super().__init__()
        self._owner_context = parent
        self._tabs = tabs
        self._standalone = tabs is None
        self._accepted = False
        self._closing = False
        self.report = report
        from launcher_app.ui.workspace.quick_surface import QuickSurface
        components = report.get('components', [])
        defaults = set(report.get('defaultSelected') or [])
        self.choices = {}
        parts = []
        for item in components:
            kind, key = item['type'], item['id']
            selected = kind != 'unknown' and key in defaults
            if selected:
                self.choices[key] = kind
            parts.append(dict(key=key, kind=kind, selected=selected, label=
                f"{t(_KIND_NAMES.get(kind, kind))}  ({item.get('root') or t('包根部')} · {item['confidence']:.0%})"))
        kinds = {item['type'] for item in components}
        client = next((item for item in components if item['type'] == 'client'), {})
        base_name = Path(report['sourceName']).name
        for suffix in ('.tar.gz', '.tar.xz', '.mrpack', '.zip', '.tgz', '.tar'):
            if base_name.casefold().endswith(suffix):
                base_name = base_name[:-len(suffix)]
                break
        base_name = base_name or t('导入的整合包')
        self.loaders = ['', 'fabric', 'forge', 'neoforge', 'quilt']
        detected = client.get('loader')
        properties = dict(report=_report_text(report), parts=parts,
            clientFields=bool(kinds & {'client', 'unknown'}), serverFields=bool(kinds & {'server', 'unknown'}),
            aiAvailable=ai_callback is not None, clientName=base_name, serverName=base_name + '-server',
            mcVersion=client.get('minecraftVersion') or '',
            loaderIndex=self.loaders.index(detected) if detected in self.loaders else 0,
            labels=dict(intro=t('AMCL 已完成严格扫描。请分别选择要安装的组件；每项独立处理，某一项失败不会撤销其他成功项。'),
                unknownOptions=[t('仅查看，不安装'), t('我确认它是客户端'), t('我确认它是服务端')],
                loaders=[t('(原版 / 未知)'), *self.loaders[1:]], client=t('客户端名称：'),
                server=t('服务端名称：'), version=t('Minecraft 版本：'), loader=t('客户端加载器：'),
                ai=t('让 AI 整理作者说明'), close=t('仅查看，关闭'), install=t('按勾选项导入')))
        if self._standalone:
            self._surface = QuickSurface('SmartImport.qml', properties, None)
            self._surface.setWindowTitle(t('智能导入 · 检测结果'))
            self._surface.resize(760, 680)
            self._surface.installEventFilter(self)
            self.finished.connect(self._surface.deleteLater)
            self.form = self._surface.rootObject()
        else:
            self._surface = tabs.host
            self.form = tabs.create_smart_import(properties)
        self.setParent(self._surface)
        self.form.choose.connect(self._choose_component)
        self.form.install.connect(self._accept_checked)
        self.form.cancel.connect(self.reject)
        if ai_callback:
            self.form.ask.connect(lambda: ai_callback(report))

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
        if not self._standalone:
            self.show()
            return 0
        loop = QEventLoop()
        self.finished.connect(loop.quit)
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
            hub.finish_task(self._status_task_id, 'cancelled', t('仅查看，未执行导入。'))
            self._hide_task_details(hub)
        else:
            self.hide()
        self.finished.emit(0)

    def close(self):
        self.reject()

    def accept(self):
        if self._closing:
            return
        selection = self.selection()
        self._accepted = True
        self._closing = True
        hub = self._hub()
        if not self._standalone and hub and getattr(self, '_status_task_id', None):
            hub.finish_task(self._status_task_id, 'completed', t('导入配置已确认。'))
            self._hide_task_details(hub)
        else:
            self.hide()
        self.finished.emit(1)
        self.accepted.emit(selection)

    def _choose_component(self, key, kind):
        if kind:
            self.choices[key] = kind
        else:
            self.choices.pop(key, None)
        self.form.setProperty('notice', '')

    def _accept_checked(self):
        if not self.choices:
            self.form.setProperty('notice', t('请勾选至少一个组件，或者选择“仅查看”。'))
            return
        if 'client' in self.choices.values() and not self.selection()['mc_version']:
            if not any(item.get('minecraftVersion') and item['type'] == 'client'
                       and item['id'] in self.choices for item in self.report['components']):
                self.form.setProperty('notice', t('扫描器无法确定客户端版本，请填写例如 1.20.1。'))
                return
        self.accept()

    def selection(self):
        parts = self.report.get('components', [])
        return dict(selected=[item['id'] for item in parts if item['id'] in self.choices],
                    type_overrides={item['id']: self.choices[item['id']] for item in parts
                                    if item['type'] == 'unknown' and item['id'] in self.choices},
                    mc_version=self.form.property('mcVersion').strip() or None,
                    loader=self.loaders[self.form.property('loaderIndex')] or None,
                    client_name=self.form.property('clientName').strip() or None,
                    server_name=self.form.property('serverName').strip() or None)


def open_smart_import_preview(parent, report, ai_callback=None, on_accept=None):
    """Open one live preview for a scanned source, retaining its selections."""
    from launcher_app.ui.task_center import task_center_for
    import hashlib
    hub = task_center_for(parent)
    identity = '\0'.join((str(report.get('source') or report['sourceName']),
                          str(report.get('sourceSha256') or ''), str(report.get('expandedBytes') or 0)))
    task_id = 'smart-import-' + hashlib.sha256(identity.encode('utf-8')).hexdigest()[:20]
    previous = None
    if hub and task_id in hub.tasks:
        previous = hub.tasks[task_id].page
        if isinstance(previous, SmartImportPreview) and not previous._closing:
            hub.show_task(task_id)
            return previous
    dialog = SmartImportPreview(report, ai_callback, parent, tabs=hub.tabs if hub else None)
    if on_accept is not None:
        dialog.accepted.connect(on_accept)
    dialogs = getattr(parent, '_smart_import_previews', [])
    dialogs.append(dialog)
    parent._smart_import_previews = dialogs
    dialog.finished.connect(lambda _code: dialogs.remove(dialog) if dialog in dialogs else None)
    if hub:
        hub.begin_task(t('智能导入 · ') + report['sourceName'], task_id=task_id,
                       page=dialog, cancel=dialog.reject)
        hub.update_task(task_id, state='idle', message=t('等待确认导入组件。'))
        hub.show_task(task_id)
        if isinstance(previous, SmartImportPreview):
            previous.deleteLater()
    else:
        dialog.exec()
    return dialog



def _source_path_for_kind(window, kind):
    if kind == 'file':
        return pick_file(
            window, t('选择整合包'), '',
            t('支持的包 (*.mrpack *.zip *.tar *.tar.gz *.tar.xz *.tgz);;所有文件 (*)'))
    if kind == 'folder':
        return pick_folder(window, t('选择整合包文件夹'))
    return ''


def _choose_source(window):
    index, _ = modal_choice(window, t('智能导入'), t('选择整合包来源。7z / RAR 请先解压成文件夹。'),
                            ['选择压缩包', '选择文件夹', t('取消')])
    return _source_path_for_kind(window, {0: 'file', 1: 'folder'}.get(index, ''))


def _ai_summary(window, report):
    dock = getattr(window, 'ai_dock', None)
    if dock is None:
        inline_notice(window, t('AI 助手不可用'), t('确定性扫描和导入仍可正常使用。'))
        return
    dock.show()
    dock.raise_()
    dock.ask(ai_author_prompt(report))


def _execute(window, report, selection):
    progress = ProgressWindow(window, t('智能导入'), '正在准备独立导入事务…')
    def work(task):
        return execute_import_plan(
            report, selection['selected'], paths.GAME_DIR,
            mc_version=selection['mc_version'], loader=selection['loader'],
            client_name=selection['client_name'], server_name=selection['server_name'],
            type_overrides=selection['type_overrides'],
            status_callback=task.report_status,
            progress_callback=lambda done, total: task.report_progress(
                min(1000, int(done * 1000 // max(1, total))), 1000))
    task = BackgroundTask(work, window)
    progress.attach(task)
    def completed(results):
        progress.close()
        lines = []
        for item in results:
            name = {'client': '客户端', 'server': '服务端', 'docs': '附加资料'}.get(item['component'], item['component'])
            lines.append(('✅ ' + name + '：' + str(item.get('result'))) if item['ok']
                         else ('❌ ' + name + '：' + item['error']))
        try:
            window.refresh_instances()
            window.home_panel.server_center.refresh()
        except Exception:
            pass
        inline_notice(window, t('智能导入结果'), '\n\n'.join(lines) or t('没有执行任何组件。'))
        from launcher_app.resources.cf_manual import show_missing_dialog
        for item in results:
            if not item['ok']:
                show_missing_dialog(window, item['error'], lambda: _execute(window, report, selection))
    task.succeeded.connect(completed)
    task.failed.connect(lambda error: (progress.close(), inline_warning(window, t('智能导入失败'), error)))
    window._smart_import_task = task
    task.start()


def start_smart_import(window, path=None, *, safety_checked=False):
    if getattr(window, '_smart_import_task', None) and window._smart_import_task.is_running:
        inline_notice(window, t('智能导入'), t('已有导入任务正在执行，请稍等。'))
        return
    if path is None:
        inline = getattr(window, '_prompt_smart_import_source', None)
        if callable(inline) and inline(
                t('选择整合包来源。7z / RAR 请先解压成文件夹。'),
                [('file', t('选择压缩包')), ('folder', t('选择文件夹'))],
                lambda kind: start_smart_import(window, _source_path_for_kind(window, kind))):
            return
        path = _choose_source(window)
    if not path:
        return
    if not safety_checked:
        from launcher_app.ui.import_safety import check_before_import
        check_before_import(window, path, lambda prepared: start_smart_import(
            window, prepared, safety_checked=True))
        return
    progress = ProgressWindow(window, t('智能导入'), '正在严格扫描来源…')
    task = BackgroundTask(
        lambda current: scan_import_source(
            path, status_callback=current.report_status,
            progress_callback=lambda done, total: current.report_progress(
                min(1000, int(done * 1000 // max(1, total))), 1000)), window)
    progress.attach(task)
    def scanned(report):
        progress.close()
        open_smart_import_preview(
            window, report, lambda value: _ai_summary(window, value),
            lambda selection: QTimer.singleShot(0, lambda: _execute(window, report, selection)))
    task.succeeded.connect(scanned)
    task.failed.connect(lambda error: (progress.close(), inline_warning(window, t('智能导入扫描失败'), error)))
    window._smart_import_task = task
    task.start()
