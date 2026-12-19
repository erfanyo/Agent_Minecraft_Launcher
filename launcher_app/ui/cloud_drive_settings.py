"""User-only, memory-only credential handoff; never a model tool argument."""
from launcher_app.core.i18n import t
from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from launcher_app.resources import cloud_drives as drive
from launcher_app.ui.workspace.quick_dialog import QuickDialog


class CloudCredentialsDialog(QuickDialog):
    def __init__(self, parent=None, selected_provider=None):
        self.providers = [
            {'value': 'quark', 'label': t('夸克网盘（Cookie）'), 'field': 'Cookie',
             'origin': 'drive-pc.quark.cn', 'site': 'https://pan.quark.cn/'},
            {'value': '123', 'label': t('123 云盘（Authorization）'), 'field': 'Authorization',
             'origin': 'yun.123pan.com', 'site': 'https://www.123pan.com/'},
            {'value': 'baidu', 'label': t('百度网盘（Cookie）'), 'field': 'Cookie',
             'origin': 'pan.baidu.com', 'site': 'https://pan.baidu.com/'},
        ]
        selected = next((index for index, provider in enumerate(self.providers)
                         if provider['value'] == selected_provider), 0)
        super().__init__(parent, 'CloudCredentials.qml', t('本机网盘登录接续'), (620, 460), {
            'providers': [provider['label'] for provider in self.providers],
            'providerIndex': selected,
            'labels': {
                'open': t('在浏览器打开官网登录'),
                'secretPlaceholder': t('仅在这里粘贴，不要发到 AI 聊天'),
                'clear': t('清除当前网盘凭证'), 'save': t('保存'), 'cancel': t('取消'),
            },
        })
        self.content.providerSelected.connect(self.select_provider)
        self.content.openOfficialSite.connect(self.open_site)
        self.content.saveSecret.connect(self.save_secret)
        self.content.forgetCredential.connect(self.forget)
        self.refresh()

    def provider(self):
        index = self.content.property('providerIndex')
        return self.providers[index] if 0 <= index < len(self.providers) else self.providers[0]

    def select_provider(self, index):
        if 0 <= index < len(self.providers):
            self.content.setProperty('providerIndex', index)
            self.refresh()

    def refresh(self):
        provider = self.provider()
        self.content.setProperty('secretText', '')
        self.content.setProperty('instructions', t(
            '1. 用浏览器登录官网。\n'
            '2. 按 F12 打开开发者工具，切到 Network（网络），刷新网盘列表。\n'
            '3. 选择 {v0} 的列表请求，在 Request Headers（请求头）复制 {v1} 的值，粘贴到下方。\n'
            '不需要复制完整请求，也不要运行网页提供的命令。凭证具有账号权限，只在本次启动中保存在内存，'
            '不写配置、不交给模型；关闭启动器后需要重新连接。').format(
                v0=provider['origin'], v1=provider['field']))
        self.content.setProperty('statusText',
            t('已提供凭证，需通过实际请求验证是否有效。') if drive._credential(provider['value']) else
            t('尚未提供凭证，可先尝试免登录浏览分享。浏览器登录不会自动授权启动器。'))

    def open_site(self):
        QDesktopServices.openUrl(QUrl(self.provider()['site']))

    def save_secret(self, secret):
        try:
            drive.set_credential(self.provider()['value'], secret)
        except ValueError:
            self.content.setProperty('statusText', t('格式不正确，请只粘贴单行凭证值。'))
            return
        self.content.setProperty('secretText', '')
        self.accept()

    def forget(self):
        drive.set_credential(self.provider()['value'], '')
        self.refresh()

    def clear_secret(self):
        from shiboken6 import isValid
        content = getattr(self, 'content', None)
        if content is not None and isValid(content):
            content.setProperty('secretText', '')

    def done(self, result):
        self.clear_secret()
        super().done(result)


def credentials_dialog(parent, selected_provider=None):
    dialog = CloudCredentialsDialog(parent, selected_provider)
    if parent is not None:
        parent.destroyed.connect(dialog.close)
    try:
        dialog.exec()
    finally:
        dialog.clear_secret()
        dialog.deleteLater()
