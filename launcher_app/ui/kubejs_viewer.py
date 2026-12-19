"""Read-only KubeJS scripts and log navigation for client and server instances."""
import os
from PySide6.QtCore import QObject
from launcher_app.core.i18n import t
from launcher_app.instances import kubejs_errors as ke
from launcher_app.instances.kubejs_scripts import MAX_PREVIEW_CHARS, TEXT_SUFFIXES, build_script_tree, is_viewable, read_script


def kubejs_viewer_properties() -> dict:
    """Initial properties for KubeScripts.qml (shared by shared scene and wrapper)."""
    return {"labels": {
        "errors": t("报错定位"), "refresh": t("刷新"), "open": t("打开目录"), "script": t("脚本"),
        "note": t("只读查看。脚本语法错误会让服务端直接启动失败——这时改脚本是唯一的排查手段。"),
    }}


class KubejsController(QObject):
    """Embedded KubeJS viewer controller for an existing KubeScripts.qml root."""

    def __init__(self, root, scene, parent=None):
        super().__init__(parent if parent is not None else scene)
        self.root = root
        self.scene = scene
        self._log_text = ""
        self.paths = []
        self.errors = []
        self.scene.choose.connect(self.choose)
        self.scene.showError.connect(self.show_error)
        self.scene.refresh.connect(self.refresh)
        self.scene.errorsOpenChanged.connect(self.reload_errors)
        self.scene.openFolder.connect(self._open_dir)
        self.refresh()

    def rootObject(self):
        return self.scene

    def refresh(self):
        def files(nodes):
            for node in nodes:
                if node["is_dir"]:
                    yield from files(node["children"])
                else:
                    yield node["path"]
        self.paths = list(files(build_script_tree(self.root))) if os.path.isdir(self.root) else []
        self.scene.setProperty("scripts", [os.path.relpath(path,self.root) for path in self.paths])
        self.scene.setProperty("title", t("{v0} · 共 {v1} 个文件").format(v0=os.path.basename(self.root),v1=len(self.paths))
                               if os.path.isdir(self.root) else t("未找到 kubejs 目录"))
        self.scene.setProperty("selected", -1)
        self.display("")

    def display(self, text, line=-1):
        self.scene.setProperty("sourceText", text)
        self.scene.setProperty("mark", line)

    def choose(self, index):
        if not 0 <= index < len(self.paths):
            return
        self.scene.setProperty("selected", index)
        path = self.paths[index]
        if not is_viewable(path):
            self.display("这种文件不支持预览，可打开目录查看。")
            return
        text, truncated, error = read_script(path)
        self.display(error or text + (f"\n…仅显示前 {MAX_PREVIEW_CHARS} 个字符。" if truncated else ""))

    def set_log(self, text):
        self._log_text = text or ""
        if self.scene.property("errorsOpen"):
            self.reload_errors()

    def reload_errors(self):
        errors = ke.parse_errors(self._log_text)
        self.errors = [record for group in ke.group_by_file(errors) for record in group["errors"]]
        self.scene.setProperty("summary", ke.summarize(errors))
        self.scene.setProperty("errors", [f"{r['relpath']}#{r['line']}  {r['kind'] or '报错'}" for r in self.errors])
        self.scene.setProperty("hint", "")

    def show_error(self, index):
        if not 0 <= index < len(self.errors):
            return
        record = self.errors[index]
        self.scene.setProperty("hint", "\n".join(ke.hints_for(record)))
        if not self.select_file(record["relpath"],record["line"]):
            self.display(f"找不到脚本文件：{record['relpath']}#{record['line']}")

    def select_file(self, relpath, line=1):
        target = ke.resolve_path(self.root, relpath)
        if target not in self.paths:
            return False
        self.scene.setProperty("selected", self.paths.index(target))
        info = ke.read_excerpt(target, line)
        if info["error"]:
            self.display(info["error"])
        else:
            self.display(f"// {relpath}#{line}\n" + info["text"], info["error_index"]+1 if info["error_index"] >= 0 else -1)
        return True

    def _open_dir(self):
        from os_platform.openpath import open_path
        if os.path.isdir(self.root):
            open_path(self.root)




def __getattr__(name):
    if name != 'KubejsViewer':
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_surface import QuickSurface

    class KubejsViewer(QuickSurface):
        """Standalone QuickSurface wrapper; keeps the legacy widget viewer API."""

        def __init__(self, root, parent=None):
            super().__init__("KubeScripts.qml", kubejs_viewer_properties(), parent)
            self.scene = self.rootObject()
            self._controller = KubejsController(root, self.scene, self)

        @property
        def root(self):
            return self._controller.root

        @root.setter
        def root(self, value):
            self._controller.root = value

        @property
        def _log_text(self):
            return self._controller._log_text

        @_log_text.setter
        def _log_text(self, value):
            self._controller._log_text = value

        @property
        def paths(self):
            return self._controller.paths

        @paths.setter
        def paths(self, value):
            self._controller.paths = value

        @property
        def errors(self):
            return self._controller.errors

        @errors.setter
        def errors(self, value):
            self._controller.errors = value

        def refresh(self):
            return self._controller.refresh()

        def display(self, text, line=-1):
            return self._controller.display(text, line)

        def choose(self, index):
            return self._controller.choose(index)

        def set_log(self, text):
            return self._controller.set_log(text)

        def reload_errors(self):
            return self._controller.reload_errors()

        def show_error(self, index):
            return self._controller.show_error(index)

        def select_file(self, relpath, line=1):
            return self._controller.select_file(relpath, line)

        def _open_dir(self):
            return self._controller._open_dir()
    globals()['KubejsViewer'] = KubejsViewer
    return KubejsViewer
