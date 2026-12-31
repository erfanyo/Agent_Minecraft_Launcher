"""Reusable Qt Quick editor for global and per-instance JVM arguments."""
import math

from launcher_app.core.i18n import t
from launcher_app.runtime.jvm_options import parse_jvm


def labels():
    return {"advanced": t("高级设置选项"), "inherit": t("跟随全局 JVM 参数"),
            "placeholder": t("额外 JVM 参数，例如 -XX:+UseG1GC\n带空格的参数请用双引号包起来"),
            "hint": t("不合适的参数可能导致启动失败。留空使用默认参数；内存大小请在上方设置。")}


def editor(value="", instance=False):
    from launcher_app.ui.jvm_options_editor import JvmOptionsEditor
    return JvmOptionsEditor(value, instance)


def __getattr__(name):
    if name != 'JvmOptionsEditor':
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_window import QuickWindow

    class JvmOptionsEditor(QuickWindow):
        def __init__(self, value="", instance=False, parent=None):
            super().__init__("JvmOptions.qml", {"labels": labels(), "jvmArguments": value or "",
                             "instance": instance, "inherited": value is None}, parent)
            root = self.rootObject()
            def resize_editor():
                self.setFixedHeight(math.ceil(root.implicitHeight()))
            root.implicitHeightChanged.connect(resize_editor)
            resize_editor()

        def isChecked(self):
            return self.rootObject().property("expanded")

        def setChecked(self, checked):
            self.rootObject().setProperty("expanded", checked)

        def values(self):
            root = self.rootObject()
            if root.property("instance") and root.property("inherited"):
                return None
            value = root.property("jvmArguments").strip()
            parse_jvm(value)
            return value
    globals()['JvmOptionsEditor'] = JvmOptionsEditor
    return JvmOptionsEditor
