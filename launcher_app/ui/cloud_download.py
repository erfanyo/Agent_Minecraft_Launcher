"""User-operated share → archive → inspection handoff, no automatic import."""
import json
from pathlib import Path
import re

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from launcher_app.ui.file_picker import pick_file

from launcher_app.core.background_tasks import BackgroundTask
from launcher_app.core.i18n import t
from launcher_app.resources import cloud_drives as drive
from launcher_app.ui.workspace.quick_dialog import QuickDialog


def extract_url(text):
    match = re.search(r'https?://[^\s<>"，。]+', text)
    if not match:
        raise drive.CloudDriveError('请粘贴网盘分享链接，可以包含分享文案。')
    url = match[0]
    drive.parse_share(url)
    return url


class CloudDownloadDialog(QuickDialog):
    def __init__(self, window):
        self.host = window
        self.session_id = ''
        self.provider = ''
        self.location = ('0', t('分享根目录'))
        self.history = []
        self.page = 1
        self.has_more = False
        self.original = None
        self.receipt = None
        self.task = None
        self.source_url = ''
        self.listing_valid = False
        labels = {
            'section': t('分享链接'),
            'urlPlaceholder': t('粘贴夸克、百度或 123 分享链接，无需先登录'),
            'passcodePlaceholder': t('提取码（链接中已有可留空）'),
            'load': t('读取分享目录'), 'back': t('上一级'), 'previous': t('上一页'), 'next': t('下一页'),
            'name': t('文件或目录'), 'size': t('大小'), 'hint': t('提示'),
            'browser': t('打开分享网页 / 登录'), 'connect': t('连接登录凭证…'),
            'download': t('下载所选原包'), 'cancel': t('取消当前请求'),
            'choose': t('已在浏览器下载，选择本地原包…'),
            'folder': t('打开原包位置 / 用火绒等杀软检查'),
            'install': t('导入已保存原包…'), 'close': t('关闭'),
            'empty': t('先读取分享目录，或进入一个没有文件的目录。'),
        }
        super().__init__(window, 'CloudDownload.qml', t('从网盘获取整合包'), (860, 700), {
            'labels': labels,
            'initialBreadcrumb': t('先读取分享；登录和下载是后续步骤。'),
            'initialStatus': t('先找出客户端、服务端候选再选择；文件名和日期只是线索，不保证“最新版”。'),
            'initialSaved': t('已保存原包：暂无'),
        })
        content = self.content
        content.openShare.connect(self.open_share)
        content.goBack.connect(self.go_back)
        content.previousPage.connect(lambda: self.load_page(self.page - 1))
        content.nextPage.connect(lambda: self.load_page(self.page + 1))
        content.enterRow.connect(self.enter_row)
        content.downloadSelected.connect(self.download_selected)
        content.cancelTask.connect(lambda: self.task.cancel() if self.task else None)
        content.openBrowser.connect(self.open_browser)
        content.connectCredentials.connect(self.login)
        content.chooseLocal.connect(self.choose_local)
        content.openOriginal.connect(self.open_original_folder)
        content.importOriginal.connect(self.import_original)
        content.selectedIndexChanged.connect(self.update_controls)
        self.update_controls()

    def _rows(self):
        rows = self.content.property('rows')
        return list(rows.toVariant() if hasattr(rows, 'toVariant') else rows or [])

    def set_status(self, text):
        self.content.setProperty('statusText', str(text))

    def busy(self):
        return bool(self.task and self.task.is_running)

    def selected(self):
        index = self.content.property('selectedIndex')
        rows = self._rows()
        return rows[index] if 0 <= index < len(rows) else None

    def update_controls(self):
        busy = self.busy()
        entry = self.selected() or {}
        review = (self.receipt or {}).get('review') or {}
        antivirus = review.get('antivirus') or {}
        properties = {
            'busy': busy,
            'listingValid': self.listing_valid,
            'canBack': not busy and self.listing_valid and bool(self.history),
            'canPrevious': not busy and self.listing_valid and bool(self.session_id) and self.page > 1,
            'canNext': not busy and self.listing_valid and self.has_more,
            'canBrowser': not busy and bool(self.source_url),
            'canConnect': not busy and bool(self.provider),
            'canDownload': not busy and self.listing_valid and bool(entry.get('archive')),
            'canCancelTask': busy,
            'canOpenOriginal': not busy and bool(self.original),
            # Import is an explicit handoff into the existing scan/preview UI.
            'canImport': not busy and bool(self.original) and
                (self.receipt or {}).get('status') == 'downloaded' and
                review.get('kind') in ('modpack-candidate', 'server-candidate') and
                antivirus.get('status') != 'attention_required',
        }
        for name, value in properties.items():
            self.content.setProperty(name, value)

    def run(self, work, done):
        if self.busy():
            return
        self.content.setProperty('progressIndeterminate', True)
        self.content.setProperty('progressValue', 0)
        self.task = BackgroundTask(lambda current: json.loads(drive.tool_result(lambda: work(current))), self)

        def deliver(result):
            if result.get('status') in ('needs_user', 'login_required', 'captcha_required'):
                self.set_status(result.get('message', '请处理登录或验证后重试；原选择保留。'))
                return
            done(result)

        self.task.succeeded.connect(deliver)
        self.task.failed.connect(lambda _: self.set_status(t('请求未完成，请检查网络或登录状态。原选择保留。')))
        self.task.cancelled_signal.connect(lambda: self.set_status(
            t('已取消当前请求。已完成原包保留，可继续浏览或重试。')))
        self.task.progress.connect(self.on_progress)
        self.task.status.connect(self.set_status)

        def finish():
            self.content.setProperty('progressIndeterminate', False)
            self.update_controls()

        self.task.finished.connect(finish)
        self.task.start()
        self.update_controls()

    def open_share(self, url=None, password=None):
        if url is None:
            url = self.content.property('shareUrl')
        if password is None:
            password = self.content.property('passcode')
        try:
            url = extract_url(str(url).strip())
        except ValueError as error:
            self.set_status(str(error))
            return
        self.set_status(t('正在读取分享目录；无需先登录，原列表会保留到新结果返回。'))
        self.source_url = url
        self.provider = drive.parse_share(url)[0]
        self.listing_valid = False
        self.session_id = ''

        def done(result):
            self.source_url = url
            self.provider = result['provider']
            self.session_id = result['session_id']
            self.history = []
            self.location = ('0', t('分享根目录'))
            self.apply_page(result)

        self.run(lambda current: drive.browse(url, str(password).strip()), done)

    def apply_page(self, result):
        self.listing_valid = True
        self.page = result['page']
        self.has_more = result['has_more']
        rows = []
        for entry in result['items']:
            hint = t('双击进入') if entry['directory'] else t('可下载原包') if entry['archive'] else t('仅查看，不执行')
            rows.append(dict(entry,
                sizeLabel=t('目录') if entry['directory'] else f"{entry['size'] / 1024**2:.1f} MB",
                hint=hint))
        self.content.setProperty('rows', rows)
        self.content.setProperty('selectedIndex', -1)
        self.content.setProperty('breadcrumb', t('{v0} · 第 {v1} 页').format(
            v0=self.location[1], v1=self.page))
        self.set_status(t('目录已读取。双击进入文件夹，选中 ZIP/MRPACK 后点击下载；需要登录会保留原选择。'))
        self.update_controls()

    def load_page(self, page, location=None, history=None):
        if not self.session_id or self.busy():
            return
        target = location or self.location

        def done(result):
            if history is not None:
                self.history = history
            self.location = target
            self.apply_page(result)

        self.set_status(t('正在读取目录，原列表暂供参考…'))
        self.run(lambda current: drive.browse(session_id=self.session_id, folder_id=target[0], page=page), done)

    def enter_row(self, index):
        rows = self._rows()
        if not 0 <= index < len(rows):
            return
        entry = rows[index]
        if entry['directory']:
            self.load_page(1, (entry['id'], entry['name']), [*self.history, self.location])

    def go_back(self):
        if self.history:
            self.load_page(1, self.history[-1], self.history[:-1])

    def login(self):
        from launcher_app.ui.cloud_drive_settings import credentials_dialog
        credentials_dialog(self.host, self.provider)
        self.set_status(t('若已连接凭证，请再次点击“下载所选原包”。网页登录本身不会自动授权启动器；也可在网页下载后选择本地原包。'))

    def open_browser(self):
        # Original user-provided share, never an API-issued signed download URL.
        if self.source_url:
            QDesktopServices.openUrl(QUrl(self.source_url))

    def download_selected(self):
        if self.busy() or not self.listing_valid:
            return
        entry = self.selected()
        if not entry or not entry.get('archive'):
            return
        import paths
        self.set_status(t('正在获取「{v0}」的下载权限…').format(v0=entry['name']))
        self.run(lambda current: drive.receive(self.session_id, entry['id'], paths.GAME_DIR,
                                               current.report_progress, current.report_status), self.show_received)

    def show_received(self, result):
        self.receipt = result
        self.original = result.get('path')
        self.content.setProperty('savedText', t('已保存原包：') + (self.original or t('当前文件不可访问')))
        review = result.get('review') or {}
        parts = [result.get('notice', '原包已接收。')]
        parts.extend(review.get('warnings') or [])
        if review.get('antivirus'):
            parts.append(review['antivirus'].get('message', ''))
        if self.original:
            parts.append('原包位置：' + self.original)
        self.set_status('\n'.join(parts))
        self.content.setProperty('progressValue', 100)
        self.update_controls()

        from launcher_app.ui.optional_notices import antivirus_notice
        antivirus_notice(self.host, review.get('antivirus'))

    def on_progress(self, done, total):
        if total:
            self.content.setProperty('progressIndeterminate', False)
            self.content.setProperty('progressValue', min(100, int(done * 100 / total)))

    def choose_local(self):
        path = pick_file(self.host, t('选择已下载的原始整合包（文件保留原位置）'), '',
                         t('整合包 (*.zip *.mrpack)'))
        if path:
            self.set_status(t('正在检查所选原包；不会移动、删除或执行文件…'))
            self.run(lambda current: drive.review_local_archive(path, current.report_status), self.show_received)

    def open_original_folder(self):
        if self.original:
            from os_platform.openpath import open_path
            open_path(str(Path(self.original).parent))

    def import_original(self):
        if self.original and self.content.property('canImport'):
            from launcher_app.ui.smart_import_ui import start_smart_import
            start_smart_import(self.host, self.original)

    def done(self, result):
        if self.busy():
            self.task.cancel()
        super().done(result)

    def closeEvent(self, event):
        if self.busy():
            self.task.cancel()
        super().closeEvent(event)


def start_cloud_download(window):
    dialog = getattr(window, '_cloud_download_dialog', None)
    if dialog is None:
        dialog = CloudDownloadDialog(window)
        window._cloud_download_dialog = dialog
    dialog.show()
    dialog.raise_()
    dialog.requestActivate()
    return dialog


def choose_classic_archive(window):
    """Local menu choice opens the local picker without another source prompt."""
    return pick_file(window, t('选择整合包'), '', t('整合包 (*.mrpack *.zip)'))
