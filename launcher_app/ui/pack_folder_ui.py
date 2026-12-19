# -*- coding: utf-8 -*-
"""「内容包目录」通用面板(插件实例分区共用)。

一个面板 = 一个目录:列出内容包、导入(文件/文件夹/zip,支持拖进来)、打开目录、
删除。YSM 皮肤、TACZ 枪包、Create 原理图、车万女仆模型包、Hotai 补丁都用它,
差别只在标题、目录名、扩展名和一句提示语——所以这些都不写进核心逻辑,由插件传进来。

放在核心的原因:插件之间不能互相 import,共享控件只能留在核心(见 docs/PLUGIN_IDEAS.md)。

`PackFolderController` 绑定共享场景里已创建的 `PackFolder.qml` 根对象；
`PackFolderPanel` 保留为独立 QuickSurface 包装；`pack_folder_scene` 是给内置
feature 分区返回 ScenePage 的入口。
"""
from launcher_app.ui.dialog_buttons import StandardButton
from launcher_app.core.i18n import t
from launcher_app.ui.ui_notifications import task_notice, task_warning, inline_notice, inline_warning, action_question
from PySide6.QtCore import QObject, QUrl
import launcher_app.resources.pack_folder as pack_folder


def pack_folder_properties(folder, *, title='', hint='', exts=(), unit='个',
                           open_label='打开目录', import_label='导入文件…',
                           recursive=False, read_only=False) -> dict:
    """Initial properties for PackFolder.qml (shared scene and wrapper)."""
    exts = tuple(exts or ())
    patterns = " ".join("*" + ext for ext in exts)
    filters = ([f"内容包 ({patterns})", "压缩包 (*.zip)"] if patterns else []) + ["所有文件 (*)"]
    return {"readOnly": read_only, "filters": filters, "labels": {
        "title": title, "hint": hint, "open": open_label, "files": import_label, "folder": t("导入文件夹…"),
        "refresh": t("刷新"), "erase": t("删除所选…"),
        "confirmDelete": t('确认删除'), "cancelDelete": t('取消'),
        "empty": "（这个目录还没有内容）" if read_only else "（这里还是空的,点「导入文件…」或把文件拖进来）",
    }}


class PackFolderController(QObject):
    """Embedded pack-folder controller for an existing PackFolder.qml root."""

    def __init__(self, folder, *, title='', hint='', exts=(), unit='个',
                 open_label='打开目录', import_label='导入文件…', on_status=None,
                 open_dir=None, recursive=False, read_only=False, scene=None,
                 host=None, parent=None):
        super().__init__(parent if parent is not None else scene)
        self.folder = folder
        self.exts = tuple(exts or ())
        self.unit = unit
        self.recursive = recursive
        self.read_only = read_only
        self._on_status = on_status
        self._open_dir = open_dir
        self.root = scene
        self.host = host
        self.paths = set()
        self.root.openFolder.connect(self.open_folder)
        self.root.refresh.connect(self.reload)
        if not read_only:
            self.root.eraseRequested.connect(self.request_delete_selected)
            self.root.erase.connect(lambda: self.delete_selected(confirm=False))
            self.root.receive.connect(lambda urls: self.import_paths([QUrl(u).toLocalFile() for u in
                    (urls.toVariant() if hasattr(urls, "toVariant") else urls)]))
        self.reload()

    def rootObject(self):
        return self.root

    def isVisible(self):
        if self.host is None:
            return bool(self.root.property("visible"))
        return bool(self.host.isVisible() and self.root.property("visible"))

    def window(self):
        if self.host is not None:
            return self.host.window()
        return self.root.window()

    def parentWidget(self):
        return self.host

    # ---------- 列表 ----------
    def reload(self):
        """重新扫目录(导入/删除/打开面板时都会走这里)。"""
        if self.recursive:
            entries = pack_folder.scan_tree(self.folder, exts=self.exts)
        else:
            entries = pack_folder.scan(self.folder, exts=self.exts)
        rows = []
        for entry in entries:
            label = entry["name"]
            if entry["is_dir"]:
                label += f"   （目录 · {entry['file_count']} 个文件）"
            rows.append(dict(label=label, path=entry["path"], tip=f"{entry['name']} · {pack_folder.human_size(entry['size'])}"))
        self.paths = {row["path"] for row in rows}
        self.root.setProperty("entries", rows)
        self.root.setProperty("selected", [])
        self.root.setProperty("summary", pack_folder.summarize(entries, self.unit))
        return entries

    def selected_paths(self):
        selected = self.root.property("selected")
        return [path for path in (selected.toVariant() if hasattr(selected, "toVariant") else selected) if path in self.paths]

    # ---------- 操作 ----------
    def open_folder(self):
        import os
        if self._open_dir is not None:
            self._open_dir(self.folder)
            return
        try:
            os.makedirs(self.folder, exist_ok=True)
            from os_platform.openpath import open_path
            open_path(self.folder)
        except Exception:
            pass

    def import_paths(self, sources):
        outcome = pack_folder.import_sources(self.folder, sources, exts=self.exts)
        self.reload()
        text = pack_folder.import_summary(outcome)
        if self._on_status is not None:
            self._on_status(text)
        errors = outcome.get('errors') or []
        if errors:
            detail = '\n'.join(f'{name}:{why}' for name, why in errors[:8])
            task_warning(self.host, t('部分文件没导入成功'), f'{text}\n\n{detail}')
        elif not outcome.get('added'):
            task_notice(
                self.host, t('没有导入任何东西'),
                t('{v0}\n\n常见原因:同名文件已经存在(不会覆盖),或者选的文件不是这个目录该放的类型。').format(v0=(text)))

    def request_delete_selected(self):
        """在面板内展开删除确认，不弹确认窗口。"""
        paths = self.selected_paths()
        if not paths:
            self.root.setProperty("confirmDeleteVisible", False)
            inline_notice(self.host, t('没有选中'), t('先在列表里选中要删除的内容包。'))
            return
        import os
        names = '、'.join(sorted(os.path.basename(p) for p in paths)[:5])
        self.root.setProperty(
            "confirmDeleteText",
            t('确定删除这 {v0} 项吗?\n\n{v1}\n\n删除后无法恢复。').format(v0=(len(paths)), v1=(names)))
        self.root.setProperty("confirmDeleteVisible", True)

    def delete_selected(self, confirm: bool = True):
        paths = self.selected_paths()
        if not paths:
            self.root.setProperty("confirmDeleteVisible", False)
            inline_notice(self.host, t('没有选中'), t('先在列表里选中要删除的内容包。'))
            return
        if confirm:
            import os
            names = '、'.join(sorted(os.path.basename(p) for p in paths)[:5])
            if action_question(
                    self.host, t('确认删除'),
                    t('确定删除这 {v0} 项吗?\n\n{v1}\n\n删除后无法恢复。').format(v0=(len(paths)), v1=(names)), StandardButton.Yes | StandardButton.No, StandardButton.Yes
            ) != StandardButton.Yes:
                return
        self.root.setProperty("confirmDeleteVisible", False)
        outcome = pack_folder.remove_paths(paths)
        self.reload()
        text = f"已删除 {len(outcome['removed'])} 项"
        errors = outcome.get('errors') or []
        if errors:
            text += f",{len(errors)} 项失败"
        if self._on_status is not None:
            self._on_status(text)
        if errors:
            detail = '\n'.join(f'{name}:{why}' for name, why in errors[:8])
            inline_warning(self.host, t('部分内容没删掉'), f'{text}\n\n{detail}')


def pack_folder_scene(folder, **kwargs):
    """ScenePage descriptor for feature instance sections in a shared scene."""
    from launcher_app.ui.quick_center import ScenePage
    properties = pack_folder_properties(
        folder, **{key: value for key, value in kwargs.items()
                   if key not in ("on_status", "open_dir", "parent")})
    return ScenePage("PackFolder.qml", properties,
                     lambda scene, host: PackFolderController(folder, **kwargs, scene=scene, host=host))




def __getattr__(name):
    if name != 'PackFolderPanel':
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_surface import QuickSurface

    class PackFolderPanel(QuickSurface):
        """一个内容包目录的管理面板。

        参数:
            folder   —— 要管理的目录(绝对路径;不存在时导入会自动创建)
            title    —— 面板顶部标题
            hint     —— 底部说明(教用户这个目录是干什么的)
            exts     —— 单文件导入/列表要认的扩展名;留空表示不限
            unit     —— 计数单位,``个`` / ``张`` / ``套``
            open_label / import_label —— 按钮文案,不同 mod 叫法不一样
            recursive —— 递归列子目录里的文件(只读目录用,如 ``hotai/``)
            read_only —— 不给导入/删除(目录是 mod 自己生成的,写进去没意义还危险)
        """

        def __init__(self, folder: str, *, title: str = '', hint: str = '', exts=(),
                     unit: str = '个', open_label: str = '打开目录',
                     import_label: str = '导入文件…', on_status=None,
                     open_dir=None, recursive: bool = False,
                     read_only: bool = False, parent=None):
            super().__init__("PackFolder.qml", pack_folder_properties(
                folder, title=title, hint=hint, exts=exts, unit=unit,
                open_label=open_label, import_label=import_label,
                recursive=recursive, read_only=read_only), parent)
            self.root = self.rootObject()
            self._controller = PackFolderController(
                folder, title=title, hint=hint, exts=exts, unit=unit,
                open_label=open_label, import_label=import_label,
                on_status=on_status, open_dir=open_dir, recursive=recursive,
                read_only=read_only, scene=self.root, host=self, parent=self)

        @property
        def folder(self):
            return self._controller.folder

        @folder.setter
        def folder(self, value):
            self._controller.folder = value

        @property
        def exts(self):
            return self._controller.exts

        @exts.setter
        def exts(self, value):
            self._controller.exts = tuple(value or ())

        @property
        def unit(self):
            return self._controller.unit

        @unit.setter
        def unit(self, value):
            self._controller.unit = value

        @property
        def recursive(self):
            return self._controller.recursive

        @recursive.setter
        def recursive(self, value):
            self._controller.recursive = value

        @property
        def read_only(self):
            return self._controller.read_only

        @read_only.setter
        def read_only(self, value):
            self._controller.read_only = value

        @property
        def paths(self):
            return self._controller.paths

        @paths.setter
        def paths(self, value):
            self._controller.paths = value

        def reload(self):
            return self._controller.reload()

        def selected_paths(self):
            return self._controller.selected_paths()

        def open_folder(self):
            return self._controller.open_folder()

        def import_paths(self, sources):
            return self._controller.import_paths(sources)

        def delete_selected(self):
            return self._controller.delete_selected()
    globals()['PackFolderPanel'] = PackFolderPanel
    return PackFolderPanel
