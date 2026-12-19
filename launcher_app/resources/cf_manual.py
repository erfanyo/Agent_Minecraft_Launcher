"""Persistent missing-file install state and browser-download handoff."""
import json
import os
import re
import shutil
from pathlib import Path

from PySide6.QtCore import QEvent, QEventLoop, QObject, QStandardPaths, Qt, QTimer, QUrl, Signal

from launcher_app.core.safe_paths import safe_child, safe_component
from launcher_app.core.task_context import checkpoint

REPORT_NAME = '.amcl-cf-missing.json'


def write_missing_report(instance, failures, files, projects):
    missing = []
    for entry, error in failures:
        file = files.get(entry['fileID'], {})
        project = projects.get(entry['projectID'], {})
        website = (project.get('links') or {}).get('websiteUrl') or f'https://www.curseforge.com/projects/{entry["projectID"]}'
        missing.append({
            'filename': file.get('fileName', ''),
            'folder': {6: 'mods', 12: 'resourcepacks', 6552: 'shaderpacks'}.get(project.get('classId'), ''),
            'sha1': next((h['value'] for h in file.get('hashes', []) if h.get('algo') == 1), ''),
            'url': f'{website.rstrip("/")}/files/{entry["fileID"]}',
            'error': error,
        })
    path = Path(instance, REPORT_NAME)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(missing, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(temporary, path)


def receive_downloads(instance, missing, directories):
    """Accept exact bytes only; never move or modify the user's source files."""
    from launcher_app.resources.downloader import sha1_of_file
    remaining = []
    for item in missing:
        checkpoint()
        name, folder, sha1 = item['filename'], item['folder'], item['sha1']
        if not name or folder not in ('mods', 'resourcepacks', 'shaderpacks') or not re.fullmatch(r'[a-fA-F0-9]{40}', sha1):
            remaining.append(item)
            continue
        safe_component(name)
        destination = Path(safe_child(instance, folder + '/' + name))
        candidates = [destination]
        filename = Path(name)
        duplicate = re.compile(re.escape(filename.stem) + r' \(\d+\)' + re.escape(filename.suffix) + '$', re.I)
        for directory in directories:
            candidates.append(Path(directory, name))
            try:
                candidates.extend(Path(entry.path) for entry in os.scandir(directory)
                                  if duplicate.fullmatch(entry.name) and entry.is_file())
            except OSError:
                pass
        found = False
        for source in candidates:
            checkpoint()
            if not source.is_file() or sha1_of_file(str(source)).lower() != sha1.lower():
                continue
            if source != destination:
                destination.parent.mkdir(parents=True, exist_ok=True)
                temporary = destination.with_name(destination.name + '.amcl-manual-part')
                try:
                    shutil.copyfile(source, temporary)
                    if sha1_of_file(str(temporary)).lower() != sha1.lower():
                        continue
                    os.replace(temporary, destination)
                finally:
                    temporary.unlink(missing_ok=True)
            found = True
            break
        if not found:
            remaining.append(item)
    return remaining


class MissingFilesController(QObject):
    """Missing-file receiver with embedded Quick and standalone modal hosts."""
    finished = Signal(int)

    def __init__(self, parent, report_path, missing, retry=None, tabs=None):
        super().__init__()
        from launcher_app.core.i18n import t
        from launcher_app.ui.workspace.quick_surface import QuickSurface
        self._owner_context = parent
        self._tabs = tabs
        self._standalone = tabs is None
        self.path = Path(report_path)
        self.missing = list(missing)
        self.retry = retry
        self.active = None
        self.closing = False
        self._accepted = False
        self._initial_status = t('自动下载未成功。点击官方链接下载；会自动校验并复制到实例，原下载文件保留。')
        properties = dict(
            status=self._initial_status,
            labels=dict(count=t('还缺 %1 项'), unknown=t('API 未返回文件名'), link=t('打开官方文件页面'),
                        all=t('打开全部缺失文件的官方页面'), folder=t('选择下载文件夹'),
                        check=t('检查并接收下载文件'), finish=t('已补齐，继续安装')))
        if self._standalone:
            self._surface = QuickSurface('MissingFiles.qml', properties, None)
            self._surface.setWindowTitle(t('补齐 CurseForge 文件'))
            self._surface.resize(720, 460)
            self._surface.installEventFilter(self)
            self.finished.connect(self._surface.deleteLater)
            self.root = self._surface.rootObject()
        else:
            self._surface = tabs.host
            self.root = tabs.create_missing_files(properties)
        self.setParent(self._surface)
        self.directories = [QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation)]
        self.root.openFile.connect(self.open_file)
        self.root.openAll.connect(lambda: [self.open_file(index) for index in range(len(self.missing))])
        self.root.chooseFolder.connect(self.choose_folder)
        self.root.scan.connect(self.scan)
        self.root.finish.connect(self.accept)
        self.timer = QTimer(self)
        self.timer.setInterval(3000)
        self.timer.timeout.connect(self.scan)
        self.render()
        self.timer.start()
        QTimer.singleShot(0, self.scan)

    def rootObject(self):
        return self.root

    def findChild(self, *args):
        return self.root.findChild(*args)

    def property(self, name):
        return self.root.property(name)

    def setProperty(self, name, value):
        return self.root.setProperty(name, value)

    def window(self):
        return self._surface.window()

    def parentWidget(self):
        return self._surface.parentWidget()

    def isVisible(self):
        return self._surface.isVisible() if self._standalone else self.root.isVisible()

    def setVisible(self, visible):
        (self._surface if self._standalone else self.root).setVisible(visible)

    def show(self):
        self.setVisible(True)

    def hide(self):
        self.setVisible(False)

    @staticmethod
    def _hide_task_details(hub):
        if hub.details is not None:
            hub.details.hide()
        else:
            dock = getattr(hub.owner, 'ai_dock', None)
            if dock is not None:
                dock.hide()

    def _hub(self):
        from launcher_app.ui.task_center import task_center_for
        return task_center_for(self)

    def _set_status(self, message, state=None):
        self.root.setProperty('status', message)
        hub = self._hub()
        task_id = getattr(self, '_status_task_id', None)
        if not self._standalone and hub and task_id in hub.tasks:
            hub.update_task(task_id, message=message, state=state)

    def _shutdown(self):
        self.closing = True
        self.timer.stop()
        if self.active is not None and self.active.is_running:
            self.active.cancel()

    def exec(self):
        if not self._standalone:
            self.show()
            return 0
        loop = QEventLoop()
        self.finished.connect(loop.quit)
        self._surface.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.show()
        loop.exec()
        self._shutdown()
        return int(self._accepted)

    def eventFilter(self, watched, event):
        if self._standalone and watched is self._surface and event.type() == QEvent.Type.Close:
            event.accept()
            self.reject()
            return True
        return super().eventFilter(watched, event)

    def reject(self):
        if not self._standalone:
            hub = self._hub()
            if hub and getattr(self, '_status_task_id', None):
                self._hide_task_details(hub)
            return
        self._shutdown()
        self.hide()
        self.finished.emit(0)

    def close(self):
        self.reject()

    def accept(self):
        if self.missing or self.closing:
            return
        self._accepted = True
        self.timer.stop()
        from launcher_app.core.i18n import t
        hub = self._hub()
        if not self._standalone and hub and getattr(self, '_status_task_id', None):
            self.closing = True
            hub.finish_task(self._status_task_id, 'completed', t('缺失文件已补齐。'))
            self._hide_task_details(hub)
        else:
            self._shutdown()
            self.hide()
        self.finished.emit(1)
        if self.retry:
            QTimer.singleShot(0, self.retry)

    def render(self):
        self.root.setProperty('rows', self.missing)

    def received(self, result):
        if self.closing:
            return
        self.missing = result
        self.render()
        if self.missing:
            self._set_status(self._initial_status, 'incomplete')
            return
        self.timer.stop()
        from launcher_app.core.i18n import t
        self._set_status(t('文件已补齐，可以继续安装。'), 'idle')
        if self.retry is not None:
            QTimer.singleShot(0, self.accept)

    def scan(self):
        if self.closing or not self.missing or (self.active is not None and self.active.is_running):
            return
        from launcher_app.core.background_tasks import BackgroundTask
        from launcher_app.core.i18n import t
        snapshot, folders = list(self.missing), list(self.directories)
        self.active = BackgroundTask(
            lambda task: receive_downloads(str(self.path.parent), snapshot, folders), self)
        self.active.succeeded.connect(self.received)
        self.active.failed.connect(lambda error: self._set_status(t('接收失败：') + error, 'incomplete'))
        self._set_status(t('正在校验并接收下载文件…'), 'running')
        self.active.start()

    def choose_folder(self):
        from launcher_app.ui.file_picker import pick_folder
        from launcher_app.core.i18n import t
        directory = pick_folder(self._surface, t('选择下载文件夹'))
        if directory:
            self.directories.append(directory)
            self.scan()

    def open_file(self, index):
        from PySide6.QtGui import QDesktopServices
        if 0 <= index < len(self.missing):
            url = QUrl(self.missing[index]['url'])
            if url.scheme() == 'https' and (url.host() == 'curseforge.com' or url.host().endswith('.curseforge.com')):
                QDesktopServices.openUrl(url)


def show_missing_dialog(parent, error, retry=None):
    match = re.search(r'\[CF_MISSING_REPORT\](.*?)\[/CF_MISSING_REPORT\]', error, re.S)
    if not match:
        return
    path = Path(match.group(1))
    if path.name != REPORT_NAME or not path.is_file():
        return
    from launcher_app.core.i18n import t
    from launcher_app.ui.task_center import task_center_for
    import hashlib
    missing = json.loads(path.read_text(encoding='utf-8'))
    hub = task_center_for(parent)
    task_id = 'cf-missing-' + hashlib.sha256(
        os.path.normcase(os.path.abspath(str(path))).encode('utf-8')).hexdigest()[:20]
    previous = None
    if hub and task_id in hub.tasks:
        previous = hub.tasks[task_id].page
        if isinstance(previous, MissingFilesController) and not previous.closing:
            previous.retry = retry
            previous.missing = missing
            previous.render()
            hub.show_task(task_id)
            previous.scan()
            return previous
    dialog = MissingFilesController(parent, path, missing, retry, tabs=hub.tabs if hub else None)
    dialogs = getattr(parent, '_missing_file_dialogs', [])
    dialogs.append(dialog)
    parent._missing_file_dialogs = dialogs
    dialog.finished.connect(lambda _code: dialogs.remove(dialog) if dialog in dialogs else None)
    if hub:
        hub.begin_task(t('补齐 CurseForge 文件'), task_id=task_id, page=dialog, cancel=dialog.reject)
        hub.update_task(task_id, state='incomplete', message=dialog.root.property('status'))
        hub.show_task(task_id)
        if isinstance(previous, MissingFilesController):
            previous.deleteLater()
    else:
        dialog.exec()
    return dialog
