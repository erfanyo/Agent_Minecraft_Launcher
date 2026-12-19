"""Reusable directory + filename picker for ZIP exports."""
from __future__ import annotations
from pathlib import Path
import re

from launcher_app.core.i18n import t
from launcher_app.ui.file_picker import pick_folder
from launcher_app.ui.workspace.quick_dialog import QuickDialog


class ZipDestinationDialog(QuickDialog):
    def __init__(self, title, default_directory, default_filename, parent=None):
        self._owner = parent
        self.destination = None
        super().__init__(parent, 'ZipDestination.qml', title, (610, 230), {
            'directory': str(default_directory), 'filename': str(default_filename),
            'labels': {
                'directory': t('保存目录：'), 'filename': t('文件名：'),
                'browse': t('选择文件夹…'), 'cancel': t('取消'), 'confirm': t('确定'),
                'placeholder': t('例如 amcl-server-runtime.zip'),
            },
        })
        self.content.browse.connect(self._browse)
        self.content.confirm.connect(self._accept_checked)

    def _browse(self):
        start = self.content.property('directoryText').strip()
        if not Path(start).is_dir():
            start = str(Path(start).parent) if start else str(Path.home())
        chosen = pick_folder(self._owner, t('选择保存目录'), start)
        if chosen:
            self.content.setProperty('directoryText', chosen)

    def _accept_checked(self):
        self.content.setProperty('errorText', '')
        try:
            destination = compose_zip_destination(
                self.content.property('directoryText'), self.content.property('filenameText'))
        except ValueError as exc:
            self.content.setProperty('errorText', str(exc))
            return
        if Path(destination).exists():
            self.content.setProperty('errorText', t('文件已存在，请换一个文件名；AMCL 不会覆盖已有导出。'))
            return
        self.destination = destination
        self.accept()


def choose_zip_destination(parent, title, default_directory, default_filename):
    dialog = ZipDestinationDialog(title, default_directory, default_filename, parent)
    return dialog.destination if dialog.exec() == 1 else None


# ===================== Merged from export_paths.py =====================
"""Small path helpers shared by export UIs and headless code."""


def compose_zip_destination(directory, filename):
    directory = str(directory or '').strip()
    filename = str(filename or '').strip()
    if not directory:
        raise ValueError('请选择保存目录。')
    if not filename:
        raise ValueError('请填写文件名。')
    if Path(filename).name != filename or filename in ('.', '..'):
        raise ValueError('文件名不能包含路径或目录分隔符。')
    if re.search(r'[<>:"/\\|?*\x00-\x1f]', filename) or filename.rstrip(' .') != filename:
        raise ValueError('文件名包含 Windows 不允许的字符，或以空格/句点结尾。')
    if not filename.lower().endswith('.zip'):
        filename += '.zip'
    return str(Path(directory).expanduser().absolute() / filename)
