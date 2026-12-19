"""Qt Quick confirmations with explicit results for close and Escape."""
from launcher_app.ui.dialog_buttons import StandardButton
from launcher_app.core.i18n import t
from launcher_app.ui.workspace.quick_dialog import QuickDialog


def modal_choice(parent, title, message, labels, *, option="", default_index=-1):
    dialog = QuickDialog(parent, "Confirmation.qml", title, (480, 250), {
        "message": str(message), "choices": list(labels), "optionLabel": option, "defaultIndex": default_index})
    if parent is not None:
        parent.destroyed.connect(dialog.close)
    if default_index >= 0:
        dialog.content.focusChoice(default_index)
    result = [-1]
    def choose(index):
        result[0] = index
        dialog.close()
    dialog.content.chosen.connect(choose)
    try:
        dialog.exec()
        return result[0], dialog.content.property("checked")
    finally:
        dialog.deleteLater()


def modal_question(parent, title, message, buttons=None, default=None, *, yes_text=None, no_text=None):
    standard = StandardButton
    buttons = buttons or standard.Yes | standard.No
    if buttons == (standard.Yes | standard.No):
        choices = [(standard.Yes, yes_text or t("确认")), (standard.No, no_text or t("取消"))]
    else:
        # Map the standard flags directly; QDialogButtonBox would create a
        # temporary QWidget just to read its translated labels.
        labels = (
            (standard.Ok, t("确定")),
            (standard.Save, t("保存")),
            (standard.Yes, t("是")),
            (standard.YesToAll, t("全是")),
            (standard.No, t("否")),
            (standard.NoToAll, t("全否")),
            (standard.Abort, t("中止")),
            (standard.Retry, t("重试")),
            (standard.Ignore, t("忽略")),
            (standard.Open, t("打开")),
            (standard.Close, t("关闭")),
            (standard.Cancel, t("取消")),
            (standard.Discard, t("放弃")),
            (standard.Help, t("帮助")),
            (standard.Apply, t("应用")),
            (standard.Reset, t("重置")),
            (standard.RestoreDefaults, t("恢复默认")),
        )
        choices = [(button, text) for button, text in labels if buttons & button]
    default_index = next((i for i, (key, _) in enumerate(choices) if key == default), -1)
    index, _ = modal_choice(parent, title, message, [label for _, label in choices], default_index=default_index)
    if index >= 0:
        return choices[index][0]
    return next((key for key in (standard.Cancel, standard.No, standard.Close) if buttons & key), standard.NoButton)
