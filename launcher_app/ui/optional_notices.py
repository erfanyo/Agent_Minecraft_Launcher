"""Dismissible information only; security confirmations are never suppressible."""
from launcher_app.ui.confirmation import modal_choice
from launcher_app.core.i18n import t
def antivirus_notice(parent, result):
    if not result or result.get('status') in ('no_detection_reported', 'attention_required'):
        return
    from settings import load_settings, update_setting
    settings = load_settings()
    hidden = settings.get('dismissed_notices', [])
    if 'antivirus_unavailable' in hidden:
        return
    message = (result.get('message', '无法自动完成杀毒检查。') + "\n\n" +
        t('可打开原包位置，用火绒等本机杀软手动扫描。不再提示只隐藏此类说明，扫描状态与威胁告警仍会显示。'))
    def hide_future():
        update_setting('dismissed_notices', list(dict.fromkeys([*hidden, 'antivirus_unavailable'])))
    show_inline = getattr(parent, "_prompt_system_confirm", None)
    if callable(show_inline) and show_inline(
            message, lambda: None, confirm_label=t("关闭"),
            option_text=t('以后不再弹出此类说明'), on_option=hide_future, single_action=True):
        return
    index, skip = modal_choice(parent, t('原包尚未完成杀毒检查'), message,
        [t("关闭")], option=t('以后不再弹出此类说明'))
    if index == 0 and skip:
        hide_future()


def reset_optional_notices():
    from settings import load_settings, save_settings
    settings = load_settings()
    settings.update(dismissed_notices=[], ignore_memory_launch_advice=False,
                    backup_remind_on_exit=True, plugin_prompt_declined=[], plugin_prompt_seen=[])
    save_settings(settings)
    return settings
