"""Per-instance launch preferences. Each open page owns its instance path."""
import json
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, QUrl
from settings import load_settings
from launcher_app.core.i18n import t
from launcher_app.instances.instance_metadata import atomic_json
from launcher_app.runtime.java_manager import java_major, minecraft_java_warning
from launcher_app.runtime.jvm_options import parse_jvm
from launcher_app.ui.jvm_options_editor import labels as jvm_labels
from launcher_app.ui.memory_meter import budget_stats


def _read_options(path):
    try:
        with path.open(encoding="utf-8") as stream:
            options = json.load(stream)
    except FileNotFoundError:
        return {}
    if not isinstance(options, dict):
        raise ValueError(str(path))
    return options


def _choices(settings, path):
    rows = [{"key": "", "label": t("自动选择兼容 Java（推荐）")}]
    for major, exe in sorted((settings.get("java_paths") or {}).items(), key=lambda pair: int(pair[0]) if str(pair[0]).isdigit() else 999):
        if exe:
            rows.append({"key": exe, "label": t("Java {v0}（设置中的首选）").format(v0=major)})
    if path and all(row["key"] != path for row in rows):
        rows.append({"key": path, "label": t("当前自定义路径")})
    return rows


def launch_options_properties(directory, minecraft) -> dict:
    """Initial properties for InstanceLaunchOptions.qml (shared scene and wrapper)."""
    path = Path(directory) / "launch_options.json"
    settings = load_settings()
    try:
        options = _read_options(path)
        memory = max(0, min(64, int(options.get("memory_gb") or 0)))
    except (ValueError, TypeError, OSError) as error:
        options = {}
        memory = 0
        error_text = str(error)
    else:
        error_text = ""
    java = str(options.get("java_path") or "")
    return {
        "labels": {"memory": t("本实例内存"), "follow": t("跟随全局"), "jvm": t("JVM 启动参数"),
                   "memoryHint": t("跟随全局：使用全局的自动或手动策略；正数：本实例专用堆上限。"),
                   "java": t("Java 运行时"), "browse": t("选择…"), "save": t("保存启动选项"),
                   "chooseJava": t("为此实例选择 java.exe"),
                   "filters": t("Java (java.exe javaw.exe);;所有文件 (*)").split(";;"),
                   "autoPath": t("留空 = 自动下载/使用启动器管理的兼容 JRE"), "manage": t("打开全局 Java 管理…"),
                   "confirmSave": t("仍然保存"), "cancelSave": t("取消"),
                   "tip": t("这是【单个实例】的启动选项。Java 留空时由启动器自动准备兼容 JRE；指定路径仅在你确认该实例需要特殊 Java 时使用。")},
        "memory": memory, "stats": budget_stats(memory or settings.get("memory_gb", 0), str(path.parent)),
        "initialArgs": options.get("jvm_args") or "",
        "inheritArgs": options.get("jvm_args") is None, "jvmLabels": jvm_labels(),
        "browseFolder": QUrl.fromLocalFile(str(path.parent)), "javaPath": java,
        "javaChoices": _choices(settings, java), "notice": error_text,
    }


class InstanceLaunchOptionsController(QObject):
    """Embedded per-instance launch-options controller for an existing QML root."""

    def __init__(self, directory, minecraft, manage, scene, host, parent=None):
        super().__init__(parent if parent is not None else scene)
        self.root = scene
        self.host = host
        self.editor = scene.findChild(QObject, "instanceJvm")
        self.path = Path(directory) / "launch_options.json"
        self.minecraft = minecraft
        self.settings = load_settings()
        self.root.manage.connect(manage)
        self.root.save.connect(self.save)
        self.root.confirmSave.connect(self.confirm_save)
        self.root.javaChosen.connect(self.choose_file)
        self.root.inspectJava.connect(self.inspect)
        self.root.memoryChanged.connect(self.refresh_budget)
        self.timer = QTimer(self, interval=2000)
        self.timer.timeout.connect(lambda: self.refresh_budget() if self.isVisible() else None)
        self.timer.start()
        self.inspect()

    def rootObject(self):
        return self.root

    def isVisible(self):
        if self.host is None:
            return bool(self.root.property("visible"))
        return bool(self.host.isVisible() and self.root.property("visible"))

    def read(self):
        return _read_options(self.path)

    def stats(self, memory):
        return budget_stats(memory or self.settings.get("memory_gb", 0), str(self.path.parent))

    def refresh_budget(self):
        self.root.setProperty("stats", self.stats(self.root.property("memory")))

    def choices(self, path):
        return _choices(self.settings, path)

    def inspect(self):
        path = self.root.property("javaPath").strip()
        directory = Path(path).parent if path and Path(path).parent.is_dir() else self.path.parent
        self.root.setProperty("browseFolder", QUrl.fromLocalFile(str(directory.absolute())))
        self.root.setProperty("javaChoices", self.choices(path))
        if not path:
            hint = t("自动：启动器会下载并固定使用与该 Minecraft 版本兼容的 JRE。")
        elif not Path(path).is_file():
            hint = t("⚠ 找不到该文件；启动时会直接提示路径无效。")
        else:
            major = java_major(path)
            warning = minecraft_java_warning(self.minecraft, major)
            hint = "⚠ " + warning if warning else t("✓ 已检测到 Java {v0}，与该版本兼容。").format(v0=major)
        self.root.setProperty("javaHint", hint)

    def choose_file(self, url):
        path = url.toLocalFile()
        if path:
            self.root.setProperty("javaPath", path)
            self.inspect()

    def save(self):
        java = self.root.property("javaPath").strip()
        try:
            options = self.read()
            if self.editor.property("inherited"):
                options.pop("jvm_args", None)
            else:
                args = self.editor.property("jvmArguments").strip()
                parse_jvm(args)
                options["jvm_args"] = args
            if java:
                warning = minecraft_java_warning(self.minecraft, java_major(java))
                if warning:
                    self._pending_java_warning = (options, java)
                    self.root.setProperty("confirmText", warning + t("\n\n仍要为此实例保存该 Java 吗？"))
                    self.root.setProperty("confirmPending", True)
                    return
            self._save_options(options, java)
        except (ValueError, OSError) as error:
            self.root.setProperty("notice", str(error))

    def confirm_save(self):
        pending = getattr(self, "_pending_java_warning", None)
        self._pending_java_warning = None
        self.root.setProperty("confirmPending", False)
        if pending:
            self._save_options(*pending)

    def _save_options(self, options, java):
        try:
            options.update(memory_gb=self.root.property("memory"), java_path=java)
            atomic_json(str(self.path), options)
        except (ValueError, OSError) as error:
            self.root.setProperty("notice", str(error))
            return
        self.root.setProperty("notice", t("已保存"))




def __getattr__(name):
    if name != 'InstanceLaunchOptions':
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_surface import QuickSurface

    class InstanceLaunchOptions(QuickSurface):
        """Standalone QuickSurface wrapper; keeps the legacy widget page API."""

        def __init__(self, directory, minecraft, manage):
            super().__init__("InstanceLaunchOptions.qml", launch_options_properties(directory, minecraft))
            self.root = self.rootObject()
            self._controller = InstanceLaunchOptionsController(
                directory, minecraft, manage, self.root, self, parent=self)

        @property
        def editor(self):
            return self._controller.editor

        @property
        def path(self):
            return self._controller.path

        @path.setter
        def path(self, value):
            self._controller.path = value

        @property
        def minecraft(self):
            return self._controller.minecraft

        @minecraft.setter
        def minecraft(self, value):
            self._controller.minecraft = value

        @property
        def settings(self):
            return self._controller.settings

        @settings.setter
        def settings(self, value):
            self._controller.settings = value

        @property
        def timer(self):
            return self._controller.timer

        @timer.setter
        def timer(self, value):
            self._controller.timer = value

        def read(self):
            return self._controller.read()

        def stats(self, memory):
            return self._controller.stats(memory)

        def refresh_budget(self):
            return self._controller.refresh_budget()

        def choices(self, path):
            return self._controller.choices(path)

        def inspect(self):
            return self._controller.inspect()

        def choose_file(self, url):
            return self._controller.choose_file(url)

        def save(self):
            return self._controller.save()
    globals()['InstanceLaunchOptions'] = InstanceLaunchOptions
    return InstanceLaunchOptions
