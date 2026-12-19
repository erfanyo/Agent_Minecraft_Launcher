"""Background preflight; threat warnings cannot be dismissed globally."""
from launcher_app.ui.dialog_buttons import StandardButton
from launcher_app.ui.quick_progress import ProgressWindow
from launcher_app.ui.confirmation import modal_question
from launcher_app.ui.ui_notifications import inline_warning
from launcher_app.core.background_tasks import BackgroundTask
from launcher_app.core.i18n import t


def check_before_import(window, path, ready, *, require_modpack_format=False):
    if getattr(window, '_import_safety_task', None) and window._import_safety_task.is_running:
        return
    from settings import load_settings
    from launcher_app.resources.import_safety import prepare_import
    enabled = bool(load_settings().get('cloud_drive_defender_scan', True))
    progress = ProgressWindow(window, t('智能导入'), t('智能导入'))
    task = BackgroundTask(lambda current: prepare_import(
        path, scan_enabled=enabled, status_callback=current.report_status), window)
    progress.attach(task)
    def done(result):
        progress.close()
        if (require_modpack_format and result.get('formatChecked')
                and not result.get('modpackFormat')):
            inline_warning(
                window, t('不是可识别的整合包'),
                t('压缩包里没有找到可导入的 Minecraft 整合包结构'
                  '（Modrinth / CurseForge / 实例文件夹 / 服务端）。请换一个文件后重试。'))
            return
        antivirus = result['antivirus']
        if antivirus['status'] == 'attention_required':
            inline_warning(window, t('原包尚未完成杀毒检查'), antivirus['message'])
            return
        from launcher_app.ui.optional_notices import antivirus_notice
        antivirus_notice(window, antivirus)
        # Keep the confirmation concise; the detailed risks stay in the
        # smart-import preview.  Never claim that structural checks prove a
        # package is malware-free.
        text = '\n'.join([
            t('请确认整合包来源安全。启动器不会执行包内文件；结构检查不能替代杀毒扫描。'),
            t('原包保留：') + result['original'],
        ])
        show_inline = getattr(window, "_prompt_import_review", None)
        if callable(show_inline) and show_inline(text, lambda: ready(result['path'])):
            return
        if modal_question(window, t('智能导入'), text,
            StandardButton.Yes | StandardButton.No,
            StandardButton.No) == StandardButton.Yes:
            ready(result['path'])
    task.succeeded.connect(done)
    task.failed.connect(lambda error: (progress.close(), inline_warning(
        window, t('智能导入扫描失败'), error)))
    window._import_safety_task = task
    task.start()
