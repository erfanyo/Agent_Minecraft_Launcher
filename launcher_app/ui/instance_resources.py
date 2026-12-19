"""Qt Quick resource cards, scoped to one instance and selected save."""
import base64
from pathlib import Path

from PySide6.QtCore import QObject, QUrl
from launcher_app.core.background_tasks import BackgroundTask
from launcher_app.core.i18n import t
from launcher_app.ui.installed_resource_cards import read_card, warning, environment_label, loaded_mod_evidence


def instance_resources_properties(kind) -> dict:
    """Initial properties for InstanceResources.qml (shared scene and wrapper)."""
    title = {"mods": "Mod", "datapack": t("数据包"), "shader": t("光影包"), "resourcepack": t("资源包")}[kind]
    return {"kind": kind, "labels": {
        "all": t("一键更新 Mod"), "batch": t("批量操作"), "enable": t("启用"), "disable": t("禁用"),
        "update": t("更新"), "delete": t("删除"), "history": t("改动记录"), "graph": t("Mod 依赖网络"),
        "search": t("搜索"), "folder": t("打开目录"), "refresh": t("刷新"), "world": t("存档(数据包按存档管理):"),
        "download": t("下载{v0}…(Modrinth)").format(v0=title),
        "cancel": t("取消"),
        "hint": t("选中后可启用或禁用；按 Ctrl / Shift 多选。禁用不会删除文件。悬停卡片可查看完整名称。"),
    }}


class InstanceResourcesController(QObject):
    """Embedded instance-resource page controller for an existing InstanceResources.qml root."""

    def __init__(self, owner, kind, scene, host, parent=None):
        super().__init__(parent if parent is not None else scene)
        self.owner = owner
        self.kind = kind
        self.instance = Path(owner.inst_dir)
        self.root = scene
        self.host = host
        self.task = None
        self.hits = []
        self._pending_delete = None
        self.root.action.connect(self.action)
        self.root.confirmDelete.connect(self.confirm_delete)
        self.root.worldPicked.connect(self.pick_world)
        self.root.search.connect(self.search)
        self.root.downloadHit.connect(self.download)
        self.root.dropped.connect(lambda urls: self.import_files([QUrl(u).toLocalFile() for u in (urls.toVariant() if hasattr(urls, "toVariant") else urls)]))
        if kind == "mods":
            self.ai_pin_provider = self.pin
        self.reload()

    def rootObject(self):
        return self.root

    def isVisible(self):
        return bool((self.host is None or self.host.isVisible())
                    and self.root.property("visible"))

    def quickWindow(self):
        return self.root.window()

    def window(self):
        if self.host is not None:
            return self.host.window()
        return self.root.window()

    def parentWidget(self):
        return self.host

    def create_mod_graph(self, properties):
        self.root.createModGraph(properties)
        return self.root.property("createdModGraph")

    def pin(self, position):
        host = self.host
        surface = getattr(host, "surface", None)
        pos = None
        if surface is not None and hasattr(surface, "mapFromGlobal"):
            if hasattr(surface, "mapToScene") and hasattr(self.root, "mapFromScene"):
                point = surface.mapFromGlobal(position)
                pos = self.root.mapFromScene(surface.mapToScene(point))
            elif hasattr(self.root, "mapFromGlobal"):
                pos = self.root.mapFromGlobal(position)
        elif hasattr(host, "mapFromGlobal"):
            pos = host.mapFromGlobal(position)
        elif hasattr(self.root, "mapFromGlobal"):
            pos = self.root.mapFromGlobal(position)
        if pos is None:
            return None
        name = self.root.filenameAt(pos.x(), pos.y())
        if name:
            return dict(id=str(self.directory / name), name=name, kind="mod", instance=self.instance.name,
                        directory=str(self.instance), filename=name, minecraft=self.owner._inst_base,
                        loader=self.owner._inst_loader or "vanilla")

    def pick_world(self, world):
        self.root.setProperty("world", world)
        self.root.setProperty("selected", [])
        self.reload()

    @property
    def directory(self):
        if self.kind == "datapack":
            world = self.root.property("world")
            return self.instance / "saves" / world / "datapacks" if world and Path(world).name == world and world != ".." else None
        return self.instance / {"mods":"mods","shader":"shaderpacks","resourcepack":"resourcepacks"}[self.kind]

    def import_files(self, paths):
        if self.directory and Path(self.owner.inst_dir) == self.instance:
            return self.owner._resource_import(str(self.directory), paths)
        return []

    def reload(self):
        if self.task:
            self.task.cancel()
        if self.kind == "datapack":
            worlds = self.owner._save_names()
            self.root.setProperty("worlds", worlds)
            if self.root.property("world") not in worlds:
                self.root.setProperty("world", next(iter(worlds), ""))
        directory = self.directory
        paths = sorted(directory.iterdir()) if directory and directory.is_dir() else []
        if self.kind == "mods":
            paths = [p for p in paths if p.suffix.lower() in (".disabled", ".jar")]
        rows = [dict(file=p.name,title=p.name,detail="",tip=p.name,disabled=p.name.lower().endswith(".disabled"),editable=p.is_file()) for p in paths]
        self.root.setProperty("rows", rows)
        self.root.setProperty("anchorIndex", -1)
        selected = self.root.property("selected")
        names = {p.name for p in paths}
        self.root.setProperty("selected", [n for n in (selected.toVariant() if hasattr(selected,"toVariant") else selected) if n in names])
        if not rows:
            return
        loader, minecraft = self.owner._inst_loader, self.owner._inst_base
        def enrich(task):
            loaded, stamp = loaded_mod_evidence(str(directory))
            result = []
            for path, row in zip(paths, rows):
                if task.cancelled:
                    break
                row = dict(row)
                if row["editable"]:
                    try:
                        stat = path.stat()
                        data = read_card(str(path), stat.st_mtime_ns, stat.st_size)
                        warn = warning(data, loader, minecraft, not row["disabled"] and data.get("id") in loaded and stamp >= stat.st_mtime_ns)
                        row["title"] = ("[已禁用] " if row["disabled"] else "") + (data.get("name") or path.name)
                        row["detail"] = warn or data.get("description") or path.name
                        row["tip"] = "\n".join(filter(None,[path.name, environment_label(data), row["detail"]]))
                        if data.get("image"):
                            row["icon"] = "data:image/png;base64," + base64.b64encode(data["image"]).decode("ascii")
                    except OSError:
                        pass
                result.append(row)
            return result
        task = self.task = BackgroundTask(enrich, self)
        task.succeeded.connect(lambda result: self.root.setProperty("rows", result) if self.task is task else None)
        task.finished.connect(lambda: setattr(self,"task",None) if self.task is task else None)
        task.finished.connect(task.deleteLater)
        task.start()

    def action(self, key, names):
        owner = self.owner
        if Path(owner.inst_dir) != self.instance:
            return
        if key == "refresh":
            self.reload()
        elif key == "history":
            owner._show_resource_history()
        elif key == "graph":
            owner._open_dep_graph()
        elif not self.directory:
            self.root.setProperty("status", t("还没有存档,先创建一个世界后再管理数据包"))
        elif key == "folder":
            owner._open_dir(str(self.directory))
        elif key in ("enable","disable","delete","update","all"):
            files = owner._mod_files() if key == "all" else names.toVariant() if hasattr(names,"toVariant") else names
            loader = owner._inst_loader if self.kind == "mods" else "minecraft" if self.kind == "resourcepack" else self.kind
            if key == "delete":
                self.request_delete(list(files or []), loader)
                return
            owner._resource_action(str(self.directory), list(files), "update" if key == "all" else key, loader)

    def request_delete(self, files, loader):
        """在资源页内展开删除确认，不弹确认窗。"""
        if not files:
            return
        self._pending_delete = (list(files), loader)
        message = t('删除所选资源？之后可从改动记录回滚。')
        if len(files) > 1:
            message += f' ({len(files)})'
        self.root.setProperty("confirmDeleteText", message)
        self.root.setProperty("confirmDeletePending", True)

    def confirm_delete(self):
        self.root.setProperty("confirmDeletePending", False)
        pending = self._pending_delete
        self._pending_delete = None
        if not pending:
            return
        files, loader = pending
        self.owner._resource_action(str(self.directory), files, "delete", loader, confirm=False)

    def job(self, work, success):
        self.root.setProperty("busy", True)
        task = BackgroundTask(work, self)
        task.succeeded.connect(success)
        task.failed.connect(lambda message: self.root.setProperty("status", message))
        task.finished.connect(lambda: self.root.setProperty("busy", False))
        task.finished.connect(task.deleteLater)
        task.start()

    def search(self, term):
        from launcher_app.resources.modrinth import search_mods
        if self.root.property("busy") or not term.strip():
            return
        def found(hits):
            self.hits = hits
            self.root.setProperty("hits", [{"title": h["title"]} for h in hits])
            self.root.setProperty("status", "" if hits else t("没有结果"))
        self.job(lambda _: search_mods(term, None, None, limit=12, project_type=self.kind), found)

    def download(self, index):
        from tempfile import TemporaryDirectory
        from launcher_app.resources.modrinth import download_mod
        directory = self.directory
        if not directory or self.kind == "datapack" and not directory.parent.is_dir():
            self.root.setProperty("status", t("还没有存档,先创建一个世界后再下载数据包"))
            return
        if self.root.property("busy") or not 0 <= index < len(self.hits):
            return
        slug, version = self.hits[index]["slug"], self.owner._game_version()
        stage = TemporaryDirectory()
        def receive(name):
            if not name:
                self.root.setProperty("status", t("该项目没有可下载的文件版本"))
            elif Path(self.owner.inst_dir) == self.instance and (self.kind != "datapack" or directory.parent.is_dir()):
                self.owner._resource_import(str(directory), [str(Path(stage.name) / name)])
        self.job(lambda _: download_mod(slug, version, None, stage.name, strict=True), receive)




def __getattr__(name):
    if name != 'InstanceResources':
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_surface import QuickSurface

    class InstanceResources(QuickSurface):
        """Standalone QuickSurface wrapper; keeps the legacy widget page API."""

        def __init__(self, owner, kind):
            super().__init__("InstanceResources.qml", instance_resources_properties(kind))
            self.root = self.rootObject()
            self.owner = owner
            self.kind = kind
            self._controller = InstanceResourcesController(owner, kind, self.root, self, parent=self)
            if kind == "mods":
                self.ai_pin_provider = self._controller.pin

        @property
        def instance(self):
            return self._controller.instance

        @instance.setter
        def instance(self, value):
            self._controller.instance = Path(value)

        @property
        def hits(self):
            return self._controller.hits

        @hits.setter
        def hits(self, value):
            self._controller.hits = value

        @property
        def task(self):
            return self._controller.task

        @task.setter
        def task(self, value):
            self._controller.task = value

        @property
        def directory(self):
            return self._controller.directory

        def create_mod_graph(self, properties):
            return self._controller.create_mod_graph(properties)

        def pin(self, position):
            return self._controller.pin(position)

        def pick_world(self, world):
            return self._controller.pick_world(world)

        def import_files(self, paths):
            return self._controller.import_files(paths)

        def reload(self):
            return self._controller.reload()

        def action(self, key, names):
            return self._controller.action(key, names)

        def job(self, work, success):
            return self._controller.job(work, success)

        def search(self, term):
            return self._controller.search(term)

        def download(self, index):
            return self._controller.download(index)
    globals()['InstanceResources'] = InstanceResources
    return InstanceResources
