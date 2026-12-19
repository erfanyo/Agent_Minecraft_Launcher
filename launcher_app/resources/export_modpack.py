# -*- coding: utf-8 -*-
"""
整合包导出:把某个实例的内容按需选文件打包成 .zip(两层:可选是否带启动器)。

**界面**:类似 Windows 选程序安装路径——一个可勾选的目录树,文件夹可展开/收起;
每个文件/文件夹前有复选框。默认勾选「包内容」(mods/config/shaderpacks/资源包/数据包等),
不勾「个人游玩记录」(存档 saves/日志 logs/崩溃报告 crash-reports 等)。

**两层压缩包**:顶层开关「是否带上启动器」——开 = 打包一个外层 zip,里面含启动器 exe +
本整合包;关 = 只打包整合包内容(不含启动器)。
"""
from launcher_app.ui.ui_notifications import inline_notice
import json
from pathlib import Path
import os
import zipfile
import hashlib
import urllib.parse
import urllib.request

from PySide6.QtCore import QEvent, QEventLoop, QObject, Qt, Signal



# 顶层目录里「个人游玩记录」类(默认不勾选)
_RECORD_DIRS = {"saves", "logs", "crash-reports", "backups", "schematics",
                "backup", "world", "playerdata"}
# 顶层目录里「启动器/元数据」类(绝不打进包)
_SKIP_DIRS = {"libraries", "versions", "assets", "runtime", "_versions", ".bridge",
              "downloads", "natives", "options.txt"}
# 明确是「包内容」的顶层目录(默认勾选;其余默认不勾)
_CONTENT_DIRS = {"mods", "config", "shaderpacks", "resourcepacks", "datapacks",
                 "defaultconfigs", "kubejs", "tacz", "schematicannon", "scripts",
                 "serverconfig", "patchouli_books", "openloader"}


def _is_record(name: str) -> bool:
    return name in _RECORD_DIRS


def _is_skipped(name: str) -> bool:
    return name in _SKIP_DIRS


def _is_content(name: str) -> bool:
    return name in _CONTENT_DIRS


def _lookup_modrinth(sha1: str) -> dict | None:
    """按 sha1 查 Modrinth 的 version_file,返回 version 对象(含 project_id/files/dependencies)或 None。"""
    if not sha1:
        return None
    try:
        url = "https://api.modrinth.com/v2/version_file/%s?algorithm=sha1" % urllib.parse.quote(sha1)
        req = urllib.request.Request(url, headers={"User-Agent": "AgentLauncher/0.4"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None


class PackExportDialog(QObject):
    """Pack export controller with embedded Quick and standalone hosts."""
    finished = Signal(int)

    def __init__(self, inst_id: str, inst_dir: str, parent=None,
                 base: str = "", loader: str = "", loader_version: str = "",
                 server_mode=False, tabs=None):
        super().__init__()
        self._owner_context = parent
        self._tabs = tabs
        self._standalone = tabs is None
        self.server_mode = server_mode
        self.inst_id = inst_id
        self.inst_dir = inst_dir
        self.base = base            # 基础(MC)版本,如 1.20.1(用于 .mrpack 依赖)
        self.loader = loader        # fabric / forge / neoforge
        self.loader_version = loader_version   # 如 0.19.3 / 47.4.23 / 21.1.248
        self._export_task = None
        from launcher_app.ui.workspace.quick_surface import QuickSurface
        if self._standalone:
            self.page = QuickSurface("PackExport.qml", {"serverMode": server_mode}, None)
            self._surface = self.page
            self._surface.setWindowTitle(("导出为服务端 · " if server_mode else "导出整合包 · ") + inst_id)
            self._surface.setMinimumSize(720, 660)
            self._surface.resize(720, 660)
            self._surface.installEventFilter(self)
            self.finished.connect(self._surface.deleteLater)
            self.root = self.page.rootObject()
        else:
            self._surface = tabs.host
            self.page = self._surface
            self.root = tabs.create_pack_export({"serverMode": server_mode})
        self.setParent(self._surface)
        self.entries = {}
        self.expanded = set()
        self._scan(Path(inst_dir), True)
        self.root.check.connect(self._check)
        self.root.expand.connect(self._expand)
        self.root.checkAll.connect(self._check_all)
        self.root.start.connect(self._do_export)
        self.root.confirmExport.connect(self._confirm_server_export)
        self.root.cancelExport.connect(self._cancel_export_confirm)
        self.root.destination.connect(lambda url: self.root.setProperty("output", url.toLocalFile()))
        self._refresh_tree()

    # ---- Quick host compatibility ----
    def rootObject(self):
        return self.root

    def findChild(self, *args):
        return self.root.findChild(*args)

    def property(self, name):
        return self.root.property(name)

    def setProperty(self, name, value):
        return self.root.setProperty(name, value)

    def window(self):
        return self._surface.window()

    def parentWidget(self):
        return self._surface.parentWidget()

    def isVisible(self):
        return self._surface.isVisible() if self._standalone else self.root.isVisible()

    def setVisible(self, visible):
        (self._surface if self._standalone else self.root).setVisible(visible)

    def show(self):
        self.setVisible(True)

    def hide(self):
        self.setVisible(False)

    def setEnabled(self, enabled):
        self.root.setProperty("enabled", enabled)

    def exec(self):
        if not self._standalone:
            self.show()
            return 0
        loop = QEventLoop()
        self.finished.connect(loop.quit)
        self._surface.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.show()
        loop.exec()
        return 0

    def eventFilter(self, watched, event):
        if self._standalone and watched is self._surface and event.type() == QEvent.Type.Close:
            if self._export_task is not None and self._export_task.is_running:
                event.ignore()
            else:
                event.accept()
                self.hide()
                self.finished.emit(0)
            return True
        return super().eventFilter(watched, event)

    @staticmethod
    def _hide_task_details(hub):
        if hub.details is not None:
            hub.details.hide()
        else:
            dock = getattr(hub.owner, 'ai_dock', None)
            if dock is not None:
                dock.hide()

    def reject(self):
        if self._export_task is not None and self._export_task.is_running:
            return
        from launcher_app.ui.task_center import task_center_for
        hub = task_center_for(self)
        if not self._standalone and hub and getattr(self, '_status_task_id', None):
            self._hide_task_details(hub)
            return
        self.hide()
        self.finished.emit(0)

    def close(self):
        self.reject()

    def _cancel_or_close(self):
        if self._export_task is not None and self._export_task.is_running:
            self._export_task.cancel()
        else:
            self.reject()

    def _scan(self, directory, inherited):
        from launcher_app.servers.server_export import server_content_allowed
        from launcher_app.resources.mod_deps import read_mod_metadata
        try:
            children = sorted(directory.iterdir())
        except OSError:
            return
        for path in children:
            relative = path.relative_to(self.inst_dir).as_posix()
            folder = path.is_dir()
            allowed = not (_is_skipped(path.name) or path.is_symlink() or getattr(os.path, "isjunction", lambda _: False)(path))
            checked = (_is_content(path.name) or inherited) and not _is_record(path.name)
            label = path.name
            if self.server_mode:
                allowed = allowed and server_content_allowed(relative, directory=folder)
                checked = relative.split("/")[0] == "mods"
                if allowed and checked and not folder:
                    side = (read_mod_metadata(str(path)) or {}).get("environment", "unknown")
                    label += " · " + {"client":"仅客户端（默认不选）","server":"仅服务端","both":"双端可加载"}.get(side,"适用端未知，请核对")
                    checked = side != "client"
            self.entries[relative] = dict(path=relative, label=label, folder=folder, depth=relative.count("/"),
                                          checked=bool(checked and allowed), allowed=allowed)
            if folder and allowed:
                self._scan(path, checked)

    def _refresh_tree(self):
        self.root.setProperty("entries", [dict(row, open=name in self.expanded) for name,row in self.entries.items()
            if all(parent.as_posix() in self.expanded for parent in Path(name).parents if parent != Path("."))])

    def _expand(self, path):
        self.expanded.symmetric_difference_update([path])
        self._refresh_tree()

    def _check(self, path, checked):
        for name, row in self.entries.items():
            if row["allowed"] and (name == path or name.startswith(path + "/")):
                row["checked"] = checked
        self._refresh_tree()

    def _check_all(self, checked):
        for row in self.entries.values():
            row["checked"] = checked and row["allowed"]
        self._refresh_tree()

    def _selected_files(self):
        return [(os.path.join(self.inst_dir, name), name) for name,row in self.entries.items()
                if row["checked"] and row["allowed"] and not row["folder"]]

    def _do_export(self, _server_confirmed=False):
        out = self.root.property("output").strip()
        if not out:
            inline_notice(self, "导出", "请先选择导出位置。", anchor=self.page)
            return
        files = self._selected_files()
        if not files:
            inline_notice(self, "导出", "没有勾选任何文件。")
            return
        fmt = self.root.property("format")
        if fmt == 'server' and not _server_confirmed:
            from launcher_app.ui.task_center import task_center_for
            hub = task_center_for(self)
            from launcher_app.ui.ui_notifications import notifications_enabled
            if self._standalone and hub and notifications_enabled():
                key = hashlib.sha256((str(self.inst_dir) + ':server').encode()).hexdigest()[:20]
                self._status_task_id = hub.begin_task('导出服务端内容', task_id='export-' + key)
            self.root.setProperty("confirmMessage",
                    '会打包勾选的 Mod 和配置并生成服务端清单，不包含服务端运行库。\n'
                    '仅客户端 Mod 默认不选；适用端未知的 Mod 不会自动删除，请自行核对依赖。\n'
                    '配置和脚本可能包含密钥或私人信息，请展开文件树审核；不能保证自动脱敏。\n'
                    '导入后可用“补全运行库”安装受支持的 Forge/NeoForge，其他加载器需手工安装。继续？')
            self.root.setProperty("confirmPending", True)
            return
        # 目标扩展名按格式对齐
        want_ext = ".mrpack" if fmt == "mrpack" else ".zip"
        if not out.lower().endswith(want_ext):
            out += want_ext
            self.root.setProperty("output", out)
        from launcher_app.ui.task_center import task_center_for
        from launcher_app.ui.ui_notifications import notifications_enabled
        hub = task_center_for(self)
        if not notifications_enabled():
            hub = None
        if os.path.exists(out):
            inline_notice(self, '文件已存在', '请选择一个尚不存在的新文件名。', anchor=self.page)
            if fmt == 'server' and hub:
                hub.finish_task(self._status_task_id, 'cancelled')
            return
        from launcher_app.core.background_tasks import BackgroundTask
        from launcher_app.servers.server_staging import server_staging_directory
        from launcher_app.core.task_context import checkpoint
        task_id = getattr(self, '_status_task_id', None) if hub else None
        if hub and task_id not in hub.tasks:
            key = hashlib.sha256((str(self.inst_dir) + ':' + str(fmt)).encode()).hexdigest()[:20]
            task_id = hub.begin_task('导出整合包 · ' + self.inst_id, task_id='export-' + key)
        self._status_task_id = task_id
        self._export_include_launcher = self.root.property("includeLauncher")
        self.setEnabled(False)
        class Progress:
            def __init__(self, task):
                self.task = task
            def setValue(self, value):
                self.task.report_progress(value, len(files))
            def setLabelText(self, text):
                self.task.report_status(text)
        def work(task):
            if fmt == 'server':
                from launcher_app.servers.server_export import export_server_template
                return export_server_template(self.inst_dir, out, files, self.base, self.loader, self.loader_version)
            task.report_status('正在匹配来源并准备打包…' if fmt == 'mrpack' else '正在打包…')
            with server_staging_directory(prefix='.amcl-modpack-export-', dir=os.path.dirname(os.path.abspath(out)),
                                          status=task.report_status) as temporary:
                staged = os.path.join(temporary, 'pack.zip')
                writer = self._write_mrpack if fmt == 'mrpack' else self._write_cfzip if fmt == 'curseforge' else self._write_flat_zip
                writer(staged, files, Progress(task))
                checkpoint()
                task.report_status('正在保存压缩包…')
                total = os.path.getsize(staged)
                with open(staged, 'rb') as src, open(out, 'xb') as dst:
                    try:
                        done = 0
                        while chunk := src.read(1024 * 1024):
                            checkpoint()
                            dst.write(chunk)
                            done += len(chunk)
                            task.report_progress(done, total)
                    except BaseException:
                        dst.close()
                        os.unlink(out)
                        raise
            return out
        task = self._export_task = BackgroundTask(work, hub or self)
        if hub:
            hub.tasks[task_id].cancel = task.cancel
            hub.attach_background(task, task_id, finish=False)
            task.succeeded.connect(lambda path: hub.finish_task(task_id, message=f"导出完成：{path}"))
        task.succeeded.connect(lambda path: self.root.setProperty("message", f"导出完成：{path}"))
        task.failed.connect(lambda error: self.root.setProperty("message", error))
        task.cancelled_signal.connect(lambda: self.root.setProperty("message", "导出已取消"))
        task.status.connect(lambda message: self.root.setProperty("message", message))
        task.finished.connect(lambda: self.setEnabled(True))
        task.start()

    def _confirm_server_export(self):
        self.root.setProperty("confirmPending", False)
        self._do_export(True)

    def _cancel_export_confirm(self):
        self.root.setProperty("confirmPending", False)
        from launcher_app.ui.task_center import task_center_for
        from launcher_app.ui.ui_notifications import notifications_enabled
        hub = task_center_for(self)
        if hub and notifications_enabled() and getattr(self, "_status_task_id", None):
            hub.finish_task(self._status_task_id, 'cancelled')

    def _write_flat_zip(self, out, files, progress):
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
            for idx, (disk, rel) in enumerate(files):
                progress.setValue(idx)
                progress.setLabelText(f"打包: {rel}")
                if os.path.isfile(disk):
                    zf.write(disk, "instance/" + rel.replace(os.sep, "/"))
                progress.setValue(idx + 1)
            if self._export_include_launcher if hasattr(self, '_export_include_launcher') else self.root.property("includeLauncher"):
                exe = self._find_launcher_exe()
                if exe:
                    zf.write(exe, "AgentMinecraftLauncher.exe")

    def _write_cfzip(self, out, files, progress):
        """写 CurseForge .zip:manifest.json + overrides/ 下的勾选文件。

        v1:勾选文件全放 overrides/(导入时覆盖进实例);files[] 留空(不做 CurseForge 哈希回填,
        避免联网/缺失 API key —— 与 mrpack 一致的保守策略,可导入但模组走 overrides)。
        manifestType=minecraftModpack / manifestVersion=1,CurseForge 与多数启动器可识别。"""
        import json as _json
        manifest = {
            "minecraft": {
                "version": self.base,
                "modLoaders": [{"id": f"{self.loader}-{self.loader_version}", "primary": True}] if self.loader and self.loader_version else [],
            },
            "manifestType": "minecraftModpack",
            "manifestVersion": 1,
            "name": self.inst_id,
            "version": "1.0.0",
            "author": "Agent Minecraft Launcher",
            "files": [],
            "overrides": "overrides",
        }
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("manifest.json", _json.dumps(manifest, ensure_ascii=False, indent=2))
            for idx, (disk, rel) in enumerate(files):
                progress.setValue(idx)
                progress.setLabelText(f"打包: {rel}")
                if os.path.isfile(disk):
                    zf.write(disk, "overrides/" + rel.replace(os.sep, "/"))
                progress.setValue(idx + 1)
            if self._export_include_launcher if hasattr(self, '_export_include_launcher') else self.root.property("includeLauncher"):
                exe = self._find_launcher_exe()
                if exe:
                    zf.write(exe, "AgentMinecraftLauncher.exe")

    def _write_mrpack(self, out, files, progress):
        """写 Modrinth .mrpack:modrinth.index.json + overrides/ 下的勾选文件。

        v1:把所有勾选文件放 overrides/(导入时直接覆盖进实例);files[] 留空
        (不做 Modrinth 哈希回填,避免联网;完全体再补)。dependencies 写 minecraft + 加载器。"""
        import json as _json
        deps = {}
        if self.base:
            deps["minecraft"] = self.base
        lk = {"fabric": "fabric-loader", "quilt": "quilt-loader", "forge": "forge", "neoforge": "neoforge"}.get(self.loader or "")
        if lk and self.loader_version:
            deps[lk] = self.loader_version
        index = {
            "formatVersion": 1,
            "game": "minecraft",
            "versionId": self.inst_id,
            "name": self.inst_id,
            "summary": f"由 Agent Minecraft Launcher 从实例 {self.inst_id} 导出",
            "files": [],
            "dependencies": deps,
        }
        # 哈希回填:mods/ 里的 jar 若能在 Modrinth 匹配到版本 → 放进 files[](导入时走 Modrinth 下载+依赖);
        # 匹配不到(本地/非 Modrinth)或非 mods/ 文件 → 放 overrides/。
        modrinth_files = []
        override_files = []
        for disk, rel in files:
            rel_posix = rel.replace(os.sep, "/")
            low = rel_posix.lower()
            if low.startswith("mods/") and low.endswith(".jar"):
                sha1 = self._sha1_of(disk)
                vm = _lookup_modrinth(sha1) if sha1 else None
                if vm:
                    # 收集 mod 依赖(required 项目 → 也放进 files 的 dependencies)
                    deps_of = self._collect_modrinth_deps(vm)
                    primary = next((f for f in (vm.get("files") or []) if f.get("primary")), None) \
                              or (vm.get("files") or [{}])[0]
                    modrinth_files.append({
                        "path": rel_posix,
                        "hashes": primary.get("hashes") or {"sha1": sha1},
                        "env": {"client": "required", "server": "required"},
                        "downloads": primary.get("url") and [primary.get("url")] or [],
                        "fileSize": primary.get("size", 0),
                        "dependencies": deps_of,
                    })
                    continue
            override_files.append((disk, rel_posix))
        index["files"] = modrinth_files
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr('modrinth.index.json', _json.dumps(index, ensure_ascii=False, indent=2))
            for idx, (disk, rel_posix) in enumerate(override_files):
                progress.setValue(idx)
                progress.setLabelText(f"打包: {rel_posix}")
                if os.path.isfile(disk):
                    zf.write(disk, "overrides/" + rel_posix)
                progress.setValue(idx + 1)
            if self._export_include_launcher if hasattr(self, '_export_include_launcher') else self.root.property("includeLauncher"):
                exe = self._find_launcher_exe()
                if exe:
                    zf.write(exe, "AgentMinecraftLauncher.exe")

    @staticmethod
    def _sha1_of(path: str) -> str:
        try:
            h = hashlib.sha1()
            with open(path, "rb") as f:
                for chunk in iter(lambda: f.read(65536), b""):
                    h.update(chunk)
            return h.hexdigest()
        except Exception:
            return ""

    @staticmethod
    def _collect_modrinth_deps(vm: dict) -> list:
        """从 Modrinth version 的 dependencies 里取 required(必装)的项目依赖。"""
        out = []
        for d in (vm.get("dependencies") or []):
            if d.get("dependency_type") == "required":
                proj = d.get("project_id")
                ver = d.get("version_id")
                if proj or ver:
                    out.append({"project_id": proj, "version_id": ver})
        return out

    def _find_launcher_exe(self) -> str | None:
        """找启动器 exe(打包后 = exe 同目录;源码运行回退到 dist/)。"""
        import sys
        if getattr(sys, "frozen", False):
            exe = os.path.join(os.path.dirname(sys.executable), "AgentMinecraftLauncher.exe")
            return exe if os.path.isfile(exe) else None
        import paths
        cand = os.path.join(paths.BASE_DIR, "dist", "AgentMinecraftLauncher.exe")
        return cand if os.path.isfile(cand) else None


def open_pack_export(parent, *, instance_id, instance_dir, base='', loader='',
                     loader_version='', server_mode=False):
    """Open one persistent export editor per instance and export mode."""
    from launcher_app.ui.task_center import task_center_for
    hub = task_center_for(parent)
    mode = 'server' if server_mode else 'pack'
    key = hashlib.sha256((os.path.normcase(os.path.abspath(instance_dir)) + ':' + mode)
                         .encode('utf-8')).hexdigest()[:20]
    task_id = 'export-' + key
    if hub and task_id in hub.tasks:
        dialog = hub.tasks[task_id].page
        if isinstance(dialog, PackExportDialog):
            hub.show_task(task_id)
            return dialog
    dialog = PackExportDialog(instance_id, instance_dir, parent, base=base, loader=loader,
                              loader_version=loader_version, server_mode=server_mode,
                              tabs=hub.tabs if hub else None)
    dialogs = getattr(parent, '_pack_export_dialogs', [])
    dialogs.append(dialog)
    parent._pack_export_dialogs = dialogs
    dialog.finished.connect(lambda _code: dialogs.remove(dialog) if dialog in dialogs else None)
    if hub:
        title = ('导出服务端内容 · ' if server_mode else '导出整合包 · ') + instance_id
        hub.begin_task(title, task_id=task_id, page=dialog, cancel=dialog._cancel_or_close)
        hub.update_task(task_id, state='idle')
        hub.show_task(task_id)
    else:
        dialog.exec()
    return dialog
