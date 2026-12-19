"""Short text and fixed-list prompts shared by launcher workflows."""
from launcher_app.core.i18n import t
from launcher_app.ui.workspace.quick_dialog import QuickDialog


def _prompt(parent, title, prompt, *, editing, text="", options=()):
    dialog = QuickDialog(parent, "ResourceDecision.qml", title, (460, 230), {
        "editing": editing, "value": text, "options": list(options),
        "labels": dict(prompt=prompt, ok=t("确定"), cancel=t("取消"))})
    try:
        dialog.exec()
        index = dialog.content.property("result")
        if editing:
            return dialog.content.property("value"), index >= 0
        return (options[index], True) if 0 <= index < len(options) else ("", False)
    finally:
        dialog.deleteLater()


def ask_text(parent, title, prompt, text=""):
    return _prompt(parent, title, prompt, editing=True, text=text)


def choose_item(parent, title, prompt, options):
    return _prompt(parent, title, prompt, editing=False, options=options)
