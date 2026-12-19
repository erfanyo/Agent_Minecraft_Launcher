"""Create or change the pinned build for an experimental Horizon instance."""
from PySide6.QtCore import QObject, QUrl
from PySide6.QtGui import QDesktopServices
from launcher_app.ui.file_picker import pick_file

from launcher_app.core.background_tasks import BackgroundTask
from launcher_app.core.i18n import t
from launcher_app.instances.horizon import HORIZON_LAUNCHER_URL, HorizonLauncher
import paths
from settings import load_settings, update_setting


class HorizonPanel(QObject):
    @staticmethod
    def labels():
        return dict(
            note=t('Horizon 是社区制作的 Rust 版 Minecraft。需要 Java 版正版账号，首次游玩前请在 Horizon Launcher 内登录。'),
            download=t('获取 Horizon Launcher'), select=t('选择已解压的启动器'),
            login=t('打开 Horizon 登录'), build=t('Horizon 构建'), refresh=t('刷新版本'))

    def __init__(self, form, host):
        super().__init__(host)
        self.form = form
        self.host = host
        self.target = None
        self._catalog_key = None
        self._catalog_task = None
        self._tags = []
        self.form.getLauncher.connect(lambda: QDesktopServices.openUrl(QUrl(HORIZON_LAUNCHER_URL)))
        self.form.chooseLauncher.connect(self._choose_launcher)
        self.form.loginRequested.connect(self._open_login)
        self.form.refreshRequested.connect(self.refresh)

    def show_for(self, instance=None):
        self.target = instance
        self.form.setProperty('heading', t('创建 Horizon 实例') if instance is None else t('更换「{name}」的 Horizon 构建').format(
            name=instance.get('name') or instance['id']))
        root, program = self._configuration()
        if self._catalog_key != (root, program):
            self.refresh()
        else:
            self._select_current_build()

    @staticmethod
    def _configuration():
        return paths.GAME_DIR, load_settings().get('horizon_launcher_path') or ''

    def selection(self):
        root, program = self._configuration()
        index = self.form.property('selectedIndex')
        version = self._tags[index] if self._catalog_key == (root, program) and 0 <= index < len(self._tags) else None
        return {'version': version,
                'instance_id': self.target['id'] if self.target else None,
                'horizon_launcher_path': program}

    def _choose_launcher(self):
        _, program = self._configuration()
        selected = pick_file(self.host, t('选择 Horizon Launcher'), program)
        if selected:
            try:
                update_setting('horizon_launcher_path', selected)
            except OSError as exc:
                self.form.setProperty('status', str(exc))
                return
            self.refresh()

    def _open_login(self):
        try:
            HorizonLauncher(*self._configuration()).open_account_ui()
        except (OSError, ValueError) as exc:
            self.form.setProperty('status', str(exc))

    def refresh(self):
        root, program = self._configuration()
        self._catalog_key = (root, program)
        if self._catalog_task is not None:
            self._catalog_task.cancel()
            self._catalog_task = None
        self.form.setProperty('launcher', program or t('首次设置时请选择上游 Horizon Launcher 的可执行文件。'))
        self._tags = []
        self.form.setProperty('builds', [])
        self.form.setProperty('configured', bool(program))
        if not program:
            self.form.setProperty('status', '')
            return

        self.form.setProperty('status', t('正在获取发行版本…'))
        task = BackgroundTask(lambda _task: HorizonLauncher(root, program).versions(), self)
        self._catalog_task = task

        def loaded(result):
            if task is not self._catalog_task:
                return
            rows, error = result
            self._tags = [tag for tag, _ in rows]
            self.form.setProperty('builds', [dict(label=t('{tag}（已安装）').format(tag=tag) if installed else tag)
                                             for tag, installed in rows])
            self._select_current_build()
            self.form.setProperty('status', error or ('' if rows else t('当前平台没有可用的 Horizon 构建。')))

        def failed(error):
            if task is self._catalog_task:
                self.form.setProperty('status', error)

        def finished():
            if task is self._catalog_task:
                self._catalog_task = None
            task.deleteLater()

        task.succeeded.connect(loaded)
        task.failed.connect(failed)
        task.finished.connect(finished)
        task.start()

    def _select_current_build(self):
        tag = self.target.get('base') if self.target else next(iter(self._tags), None)
        self.form.setProperty('selectedIndex', self._tags.index(tag) if tag in self._tags else -1)
