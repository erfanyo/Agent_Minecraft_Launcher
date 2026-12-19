"""Local import interaction with explicit ports; never reads a main window's state."""
import logging
import os
from launcher_app.ui.quick_inputs import ask_text, choose_item
from launcher_app.core.i18n import t
from launcher_app.resources.download_jobs import ArchiveImportJob
from launcher_app.resources.modpack import detect_modpack_format, suggested_instance_id
from launcher_app.ui.ui_notifications import task_notice, task_warning

logger = logging.getLogger(__name__)


class PackImportController:
    def __init__(self, *, parent, smart_enabled, smart_import, choose_archive,
                 check_archive, import_server, import_directory, submit, game_root, show_status):
        self.parent = parent
        self.smart_enabled = smart_enabled
        self.smart_import = smart_import
        self.choose_archive = choose_archive
        self.check_archive = check_archive
        self.import_server = import_server
        self.import_directory = import_directory
        self.submit = submit
        self.game_root = game_root
        self.show_status = show_status

    def import_archive(self, path=None, *, safety_checked=False, classic=True):
        if self.smart_enabled():
            self.smart_import(path or None, safety_checked=safety_checked)
            return
        path = path or self.choose_archive()
        if not path:
            return
        if not safety_checked:
            self.check_archive(path, lambda prepared: self.import_archive(
                prepared, safety_checked=True, classic=classic))
            return
        if not classic and os.path.isdir(path):
            self.import_directory(path)
            return
        try:
            fmt = detect_modpack_format(path)
        except Exception:
            logger.debug('Cannot inspect imported archive', exc_info=True)
            fmt = None
        if fmt == 'server':
            self.import_server(path)
            return
        if fmt is None:
            if classic:
                task_warning(self.parent, t('导入整合包'),
                             t('无法识别该文件的格式(既不是 Modrinth/CurseForge,也不像实例文件夹 zip)'))
            else:
                task_notice(self.parent, t('拖入文件'),
                            t('无法识别该文件为整合包(Modrinth/CurseForge/实例文件夹 zip)。'))
            return
        self._start_import(path, fmt, classic)

    def _prompt_text(self, title, prompt, default, callback):
        inline = getattr(self.parent, "_prompt_pack_import_text", None)
        if callable(inline) and inline(prompt, default, callback):
            return
        value, ok = ask_text(self.parent, title, prompt, default)
        callback((value or '').strip() if ok else None)

    def _prompt_choice(self, title, prompt, options, callback):
        inline = getattr(self.parent, "_prompt_pack_import_choice", None)
        if callable(inline) and inline(prompt, options, callback):
            return
        value, ok = choose_item(self.parent, title, prompt, options)
        callback(value if ok else None)

    def _start_import(self, path, fmt, classic):
        if fmt == 'flat':
            def got_version(value):
                if value is None:
                    return
                mc_version = value.strip()
                if not mc_version:
                    return
                def got_loader(loader):
                    self._finish_import(path, classic, mc_version,
                                        None if loader in (None, '(原版)') else loader)
                self._prompt_choice(
                    t('导入扁平整合包') if classic else t('加载器'),
                    t('加载器(可选,跳过=原版):'), ['(原版)', 'fabric', 'forge', 'neoforge'],
                    got_loader)
            self._prompt_text(
                t('导入扁平整合包'), t('该整合包没有清单,请填游戏版本(如 1.20.1):'), '', got_version)
            return
        self._finish_import(path, classic)

    def _finish_import(self, path, classic, mc_version=None, loader=None, instance_id=None):
        root = self.game_root()
        if classic and instance_id is None:
            try:
                default_id = suggested_instance_id(path)
                if default_id and os.path.isdir(os.path.join(root, 'versions', default_id)):
                    def got_name(value):
                        if value is None:
                            return
                        name = value.strip()
                        if not name:
                            return
                        self._finish_import(path, classic, mc_version, loader, name)
                    self._prompt_text(
                        t('实例名重复'), t('已存在实例「{v0}」,请为新实例命名:').format(v0=default_id),
                        default_id + '-2', got_name)
                    return
            except Exception:
                logger.debug('Optional import name preflight failed', exc_info=True)
        self.show_status('正在导入整合包...')
        self.submit(ArchiveImportJob(path, root, mc_version, loader, instance_id).run)
