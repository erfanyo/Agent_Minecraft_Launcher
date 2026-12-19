# -*- coding: utf-8 -*-
"""
"下载新实例"选项卡:左侧同级别菜单(游戏版本 / 加载器 / 光影 Mod / 优化 Mod),
点击某一项 → 右侧展示该分类的选项;选完版本树自动收起。

- 游戏版本:版本分类树,选中即收起树,并自动跳到"加载器"
- 加载器  :三张可点击的卡片(原版/Fabric/Forge),点击即选中(框选高亮);
           每张卡片右侧有展开箭头,展开后可选指定版本的加载器
- 光影 Mod:开关 + 光影 Mod 版本(随加载器变化)
- 优化 Mod:开关 + 每个优化 Mod 的版本(默认最新)

所有选择通过 state() 汇总,由主窗口拿去下载。

`DownloadTabController` 绑定共享场景里已创建的 `InstanceDownload.qml` 根对象；
`DownloadTab` 保留为独立 QuickSurface 包装（旧测试/旧入口）。
"""
from PySide6.QtCore import QObject
from PySide6.QtQuick import QQuickItem

from launcher_app.resources.fetch_versions import fetch_version_manifest
from launcher_app.core.background_tasks import BackgroundTask
from launcher_app.instances.install_options import LOADER_CHOICES, OPTIMIZE_MODS, SHADER_MODS
from launcher_app.instances.instance_metadata import HORIZON_EDITION
from launcher_app.core.i18n import t
from launcher_app.instances.loaders import list_fabric_loaders, list_forge_versions, list_neoforge_versions, list_quilt_loaders
from launcher_app.resources.modrinth import list_mod_versions
from launcher_app.ui.horizon_panel import HorizonPanel

_HORIZON_ROW = 4
STEP_TITLES = ("游戏版本", "加载器", "光影 Mod", "优化 Mod", "Rust 版 MC（实验性）")


def download_tab_properties() -> dict:
    """Initial properties for InstanceDownload.qml (shared scene and wrapper)."""
    labels = dict(steps=[dict(route=i, label=t(title)) for i, title in enumerate(STEP_TITLES)],
        versions=dict(title='选择游戏版本', hint='选择一个系列会采用推荐版本；展开后可以指定具体版本'),
        loader=dict(version=t('加载器版本:'), explain=t('LOADER_EXPLAIN')),
        shader=t('光影加载器(Iris/Oculus,支持光影包)'), opt=t('基础优化模组(Sodium 等,显著提升性能)—— 推荐'),
        horizon=HorizonPanel.labels(), initial=t('先在「游戏版本」里选一个版本'),
        importPack=t('导入整合包') + '…', start=t('开始下载实例'))
    return dict(labels=labels)


class DownloadTabController(QObject):
    """Embedded download-wizard controller for an existing InstanceDownload.qml root."""

    def __init__(self, auto_load_versions, scene, host, parent=None):
        super().__init__(parent if parent is not None else scene)
        self.setObjectName("instance_download")
        self.scene = scene
        self.host = host
        self._map_host = getattr(host, "surface", host)
        self.guide_widget = self._map_host
        self.step = 0
        self._auto_load_versions = auto_load_versions
        self.mc = ""           # 选中的游戏版本
        self.loader_key = None
        self.modrinth_loader = None
        self._expanded_loader = None    # 当前展开版本下拉的加载器 key(或 None)
        self.loader_versions = {}
        self._build_selection = {}
        self._loader_failures = set()
        self._loader_checking = set()
        self._api_versions = {}
        self._api_selection = {}
        self._mod_context = {}
        self._mod_rows = {}
        self.step_titles = STEP_TITLES

        # 异步加载:版本/Mod 列表来自网络,全部放后台线程,UI 不卡
        self._async_cache = {}      # cache_key -> 已加载的版本列表
        self._async_tasks = set()   # 保持任务对象存活，并便于窗口关闭时统一释放
        self._async_inflight = {}   # cache_key -> [(成功回调, 失败回调)]

        from launcher_app.ui.install_version_picker import InstallVersionPicker
        self.menu = self.scene.findChild(QQuickItem, 'steps')
        self.scene.navigate.connect(self._switch_panel)
        self.ai_pin_provider = self._pin_at
        self.footer = self.scene.findChild(QQuickItem, 'footer')
        self.footer.importPack.connect(self._on_import)
        self._import_cb = self._start_cb = None
        self.start_button = self.scene.findChild(QQuickItem, 'start_instance_download')
        self.start_button.clicked.connect(self._on_start)
        self.version_tree = InstallVersionPicker(self.scene.findChild(QQuickItem, 'version_tree'), self._map_host)
        self.version_tree.selected.connect(self._on_version_selected)
        self.loader_form = self.scene.findChild(QQuickItem, 'loader_panel')
        self.loader_form.selectLoader.connect(lambda key: self._select_loader(key or None))
        self.loader_form.expandLoader.connect(self._toggle_loader_versions)
        self.loader_form.selectBuild.connect(self._choose_build)
        self.loader_form.selectApi.connect(self._choose_api)
        self._sync_loader_form()
        self.shader_panel = self._bind_mod_panel('shader')
        self.optimize_panel = self._bind_mod_panel('opt')
        self.horizon_panel = HorizonPanel(self.scene.findChild(QQuickItem, 'horizon'), self.host)
        if self._auto_load_versions:
            self._load_tree()

    def rootObject(self):
        return self.scene

    def isVisible(self):
        if self.host is None:
            return bool(self.scene.property("visible"))
        return bool(self.host.isVisible() and self.scene.property("visible"))

    def window(self):
        if self.host is not None:
            return self.host.window()
        return self.scene.window()

    def parentWidget(self):
        return self.host

    def _host_override(self, name):
        host = self.host
        if host is None:
            return None
        value = getattr(host, name, None)
        if not callable(value):
            return None
        if name in getattr(host, "__dict__", {}):
            return value
        if getattr(host, "_controller", None) is self:
            return value
        # A shared center (e.g. ResourceCenter) has its own unrelated async helper;
        # only treat a host method as this page's hook when it is not such a center.
        if not hasattr(host, "download_tab"):
            return value
        return None

    def _run_async(self, *args):
        override = self._host_override("_async")
        if override is not None:
            return override(*args)
        return self._async_impl(*args)

    def _run_refresh_loader_cards(self):
        override = self._host_override("_refresh_loader_cards")
        if override is not None:
            return override()
        return self._refresh_loader_cards_impl()

    def _pin_at(self, pos):
        return self._pin_section(pos) or (self._pin_version(pos) if self.step == 0 else None)

    def guide_rect(self, name):
        if name == 'loader_panel':
            self._switch_panel(1)
            item = self.loader_form
        elif name == 'start_instance_download':
            item = self.start_button
        else:
            self._switch_panel(0)
            return self.version_tree.guide_rect(name)
        return item.mapRectToScene(item.boundingRect()).toAlignedRect()

    def _on_start(self):
        if self.step != _HORIZON_ROW and not self.mc:
            self._switch_panel(0)
            self.set_status('⚠️ 请先到「游戏版本」选择一个版本(如 1.21.1)')
            self.footer.setProperty('warning', True)
            return
        if self._start_cb:
            self._start_cb()

    def _pin_section(self, pos):
        point = self.menu.mapFromScene(self._map_host.mapFromGlobal(pos))
        index = self.menu.routeAt(point.x(), point.y())
        if not 0 <= index < len(self.step_titles):
            return None
        title = self.step_titles[index]
        descriptions = {"游戏版本": "选择要下载的 Minecraft 版本",
                        "加载器": "选择原版或 Mod 加载器及其版本",
                        "光影 Mod": "选择提供光影支持的 Mod",
                        "优化 Mod": "选择随实例安装的性能优化 Mod"}
        return {"id": "download-section:" + title, "kind": "download_section",
                "name": "下载实例 · " + title, "content": descriptions.get(title, title),
                "minecraft": self.mc or "尚未选择",
                "note": "固定的是下载设置区域，不代表执行下载或更改选项"}

    def _pin_version(self, pos):
        data = self.version_tree.data_at(pos)
        if not isinstance(data, dict):
            return None
        version = data.get("id")
        if version:
            return {"id": "mc-version:" + version, "kind": "mc_version",
                    "name": f"MC {version} 版", "content": f"MC {version} 版",
                    "minecraft": version, "version_type": data.get("type", ""),
                    "note": "用户引用的游戏版本，尚未授权下载"}
        major = data.get("__major__")
        if major:
            return {"id": "mc-series:" + major, "kind": "mc_version",
                    "name": f"MC {major}.x 系列", "content": f"MC {major}.x 系列（未指定具体版本）",
                    "recommended": data.get("recommended") or ""}
        return None

    def _bind_mod_panel(self, kind):
        form = self.scene.findChild(QQuickItem, kind)
        self._mod_rows[kind] = {}

        def select(slug, index):
            row = self._mod_rows[kind].get(slug)
            if row and 0 <= index < len(row['versions']):
                row['index'] = index

        form.selected.connect(select)
        return form

    def _load_tree(self):
        """版本清单后台加载,不阻塞界面(构造时也可能触发)。"""
        self._run_async(("tree",), fetch_version_manifest, self._fill_tree)

    def _fill_tree(self, manifest):
        if not manifest:
            self.set_status('版本列表获取失败,请检查网络')
            return
        self.version_tree.populate(manifest)

    def _on_version_selected(self, version):
        self.mc = version
        self._request_fabric_api()
        self._request_shader()
        self._request_optimize()
        # 收起版本树,自动跳到"加载器"分类
        self.set_status(f"已选版本:{self.mc}")
        self._switch_panel(1)
        # 按新版本重新检测各加载器可用性,决定显示哪些卡片
        self._run_refresh_loader_cards()

    # ================= 菜单切换 =================
    def _switch_panel(self, row):
        if row == self.step or not 0 <= row <= _HORIZON_ROW:
            return
        previous = self.step
        self.step = row
        self.scene.setProperty('step', row)
        if row == _HORIZON_ROW:
            self._show_horizon()
        elif previous == _HORIZON_ROW:
            self.start_button.setProperty('text', t('开始下载实例'))
            self.footer.setProperty('showImport', True)
            self.set_status(t('已选版本：{version}').format(version=self.mc) if self.mc else t('先在「游戏版本」里选一个版本'))
        if row == 1 and self.mc:
            self._run_refresh_loader_cards()   # 打开加载器面板时按版本刷新卡片可见性
            self._request_loader_versions(self.loader_key)   # 只刷当前加载器,异步
        elif row == 2:
            self._request_shader()
        elif row == 3:
            self._request_optimize()

    def open_horizon(self, instance=None):
        self._switch_panel(_HORIZON_ROW)
        self._show_horizon(instance)

    def _show_horizon(self, instance=None):
        self.horizon_panel.show_for(instance)
        self.start_button.setProperty('text', t('应用 Horizon 版本') if instance else t('下载并创建 Horizon 实例'))
        self.footer.setProperty('showImport', False)
        self.set_status('')

    def horizon_install_finished(self, ok):
        if self.step == _HORIZON_ROW:
            if ok:
                self.open_horizon()
                self.set_status(t('Horizon 实例已就绪'))
            self.horizon_panel.refresh()

    # ================= 异步加载(网络请求不卡 UI) =================
    def _async_impl(self, cache_key: tuple, fetch, on_done, on_error=None):
        """后台线程跑网络请求 fetch(),完成后回主线程调 on_done(版本列表)。
        结果按 cache_key 缓存,第二次直接同步回调(不重复请求)。"""
        if cache_key in self._async_cache:
            on_done(self._async_cache[cache_key])
            return
        if cache_key in self._async_inflight:
            self._async_inflight[cache_key].append((on_done, on_error))
            return
        self._async_inflight[cache_key] = [(on_done, on_error)]

        task = BackgroundTask(lambda _task: fetch(), self)
        self._async_tasks.add(task)

        def apply_result(result):
            self._async_cache[cache_key] = result
            callbacks = self._async_inflight.pop(cache_key, [])
            for callback, _error_callback in callbacks:
                try:
                    callback(result)
                except Exception:
                    pass

        def apply_error(error):
            # 网络失败不是“服务器成功返回空列表”，不能缓存，也不能据此隐藏加载器。
            callbacks = self._async_inflight.pop(cache_key, [])
            for callback, error_callback in callbacks:
                try:
                    if error_callback is not None:
                        error_callback(error)
                    else:
                        callback([])
                except Exception:
                    pass

        task.succeeded.connect(apply_result)
        task.failed.connect(apply_error)
        task.finished.connect(lambda: self._async_tasks.discard(task))
        task.start()

    def _sync_loader_form(self):
        form = self.loader_form
        form.setProperty('rows', [dict(key=k or '', label=name) for name, k, _ in LOADER_CHOICES
                         if not k or self.loader_versions.get((self.mc, k)) or (self.mc, k) in self._loader_failures])
        form.setProperty('selectedKey', self.loader_key or '')
        form.setProperty('expandedKey', self._expanded_loader or '')
        context = (self.mc, self._expanded_loader)
        builds = self.loader_versions.get(context, [])
        form.setProperty('builds', builds)
        choice = self._build_selection.get(context)
        form.setProperty('buildIndex', builds.index(choice) if choice in builds else 0)
        form.setProperty('buildStatus', t('(获取版本失败)') if context in self._loader_failures else t('LOADING'))
        versions = self._api_versions.get(self.mc, [])
        form.setProperty('apiVersions', versions)
        choice = self._api_selection.get(self.mc)
        form.setProperty('apiIndex', versions.index(choice) if choice in versions else 0)

    def _choose_build(self, index):
        context = (self.mc, self._expanded_loader)
        builds = self.loader_versions.get(context, [])
        if 0 <= index < len(builds):
            self._build_selection[context] = builds[index]

    def _choose_api(self, index):
        versions = self._api_versions.get(self.mc, [])
        if 0 <= index < len(versions):
            self._api_selection[self.mc] = versions[index]

    def _select_loader(self, key):
        if key and self.loader_versions.get((self.mc, key)) == []:
            return
        self.loader_key = key
        self.modrinth_loader = next((mr for _, k, mr in LOADER_CHOICES if k == key), None)
        self._expanded_loader = None
        self._sync_loader_form()
        self._request_loader_versions(key)
        self._request_shader()
        self._request_optimize()
        self._request_fabric_api()
        self._update_ready()

    def _request_fabric_api(self):
        mc = self.mc
        if self.loader_key != 'fabric' or not mc:
            return
        self.loader_form.setProperty('apiStatus', t('LOADING'))
        def complete(versions, failed=False):
            if self.mc != mc or self.loader_key != 'fabric':
                return
            self._api_versions[mc] = list(versions or [])
            self.loader_form.setProperty('apiStatus', t('(获取版本失败)') if failed else t('没有匹配的文件版本', 'No matching file versions'))
            self._sync_loader_form()
        self._run_async(('fa', mc), lambda: list_mod_versions('fabric-api', mc, 'fabric'),
                        complete, lambda error: complete([], True))

    def _toggle_loader_versions(self, key):
        if key != self.loader_key:
            self._select_loader(key)
        self._expanded_loader = None if self._expanded_loader == key else key
        self._sync_loader_form()
        if self._expanded_loader:
            self._request_loader_versions(key)

    def _loader_versions_of(self, key: str, mc: str | None = None) -> list:
        """返回某加载器在 self.mc 下的可用版本列表(fabric/forge/neoforge)。"""
        mc = mc or self.mc
        if key == "fabric":
            return list_fabric_loaders(mc)
        if key == 'quilt':
            return list_quilt_loaders(mc)
        if key == "forge":
            return list_forge_versions(mc)
        return list_neoforge_versions(mc)

    def _request_loader_versions(self, key=None):
        mc = self.mc
        context = (mc, key)
        if not key or not mc or context in self._loader_checking or context in self.loader_versions:
            return
        self._loader_checking.add(context)
        def complete(versions, failed=False):
            self._loader_checking.discard(context)
            if mc != self.mc:
                return
            if failed:
                self._loader_failures.add(context)
            else:
                self._loader_failures.discard(context)
                self.loader_versions[context] = list(versions or [])
                if not versions and self.loader_key == key:
                    self._select_loader(None)
            self._sync_loader_form()
        self._run_async(('loader', key, mc), lambda: self._loader_versions_of(key, mc),
                        complete, lambda error: complete([], True))

    def _refresh_loader_cards_impl(self):
        if self.loader_key and self.loader_versions.get((self.mc, self.loader_key)) == []:
            self._select_loader(None)
        self._sync_loader_form()
        for _, key, _ in LOADER_CHOICES:
            self._request_loader_versions(key)

    # ================= 光影 =================
    def _request_shader(self):
        slug = SHADER_MODS.get(self.loader_key or '')
        self._load_mod_choices('shader', self.shader_panel, [slug] if slug else [],
                               t('(未选加载器或无光影)'))

    def _request_optimize(self):
        self._load_mod_choices('opt', self.optimize_panel, OPTIMIZE_MODS.get(self.loader_key or '', []),
                               t('Fabric: Sodium + Lithium + FerriteCore\nForge: Embeddium + FerriteCore\n原版: 无'))

    def _load_mod_choices(self, kind, form, slugs, empty_hint):
        mc, loader = self.mc, self.loader_key
        context = (mc, loader)
        rows = self._mod_rows[kind]
        if self._mod_context.get(kind) == context and all(
                row['versions'] or row['pending'] for row in rows.values()):
            return
        previous = rows if self._mod_context.get(kind) == context else {}
        self._mod_context[kind] = context
        rows = {slug: dict(slug=slug, versions=[], index=0, status=t('LOADING'), pending=True)
                for slug in slugs if mc}
        self._mod_rows[kind] = rows
        form.setProperty('hint', '' if rows else empty_hint)
        form.setProperty('mods', list(rows.values()))

        def complete(slug, versions, failed=False):
            if self._mod_rows[kind] is not rows:
                return
            row = rows[slug]
            row.update(versions=list(versions or []), pending=False,
                       status=t('(获取版本失败)') if failed else t('没有匹配的文件版本', 'No matching file versions'))
            form.setProperty('mods', list(rows.values()))

        for slug, row in rows.items():
            old = previous.get(slug)
            if old and old['versions']:
                row.update(old)
                form.setProperty('mods', list(rows.values()))
                continue
            self._run_async((kind, slug, mc, loader),
                            lambda slug=slug: list_mod_versions(slug, mc, loader),
                            lambda versions, slug=slug: complete(slug, versions),
                            lambda error, slug=slug: complete(slug, [], failed=True))

    def _selected_mod_versions(self, kind):
        return {slug: row['versions'][row['index']] if row['versions'] else None
                for slug, row in self._mod_rows[kind].items()}

    # ================= 汇总与下载 =================
    def _update_ready(self):
        # 按钮始终可点:没选版本时点击会给出明确提示(见 _on_start)
        if self.mc and self.step != _HORIZON_ROW:
            loader_name = self.loader_key or "原版(无加载器)"
            self.set_status(f"已选版本:{self.mc} | 加载器:{loader_name}")

    def state(self) -> dict:
        """汇总全部选择"""
        if self.step == _HORIZON_ROW:
            return {'edition': HORIZON_EDITION, **self.horizon_panel.selection()}
        api = self._api_versions.get(self.mc, []) if self.loader_key == 'fabric' else []
        api_choice = self._api_selection.get(self.mc)
        context = (self.mc, self.loader_key)
        builds = self.loader_versions.get(context, [])
        build = self._build_selection.get(context)
        return {
            "version": self.mc,
            "loader_key": self.loader_key,
            "modrinth_loader": self.modrinth_loader,
            "shader": self.shader_panel.property('install'),
            "shader_version": next(iter(self._selected_mod_versions('shader').values()), None),
            "optimize": self.optimize_panel.property('install'),
            "loader_version": build if build in builds else next(iter(builds), None),
            "fabric_api_version": api_choice if api_choice in api else next(iter(api), None),   # 仅 Fabric 且选择了版本时非空
            "optimize_versions": self._selected_mod_versions('opt'),
        }

    def set_status(self, text: str):
        self.footer.setProperty('status', text)
        self.footer.setProperty('warning', False)

    def set_progress(self, done: int, total: int):
        self.footer.setProperty('total', max(total, 1))
        self.footer.setProperty('done', done)

    def set_busy(self, busy: bool):
        self.scene.setProperty('busy', busy)

    def bind_start(self, callback):
        """绑定"开始下载"回调(与 _on_start 并存,先检查版本再触发下载)"""
        self._start_cb = callback

    def bind_import(self, callback):
        """绑定"导入整合包"回调(选本地 .mrpack/.zip 直接导入成新实例)"""
        self._import_cb = callback

    def _on_import(self):
        """点"导入整合包":把选择交给外层(打开文件对话框 + 后台导入)"""
        if self._import_cb:
            self._import_cb()




def __getattr__(name):
    # Legacy QQuickWidget wrapper; production uses DownloadTabController in shared pages.
    if name != "DownloadTab":
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_surface import QuickSurface

    class DownloadTab(QuickSurface):
        """Standalone QuickSurface wrapper; keeps the legacy widget page API."""

        def __init__(self, parent=None, *, auto_load_versions: bool = True):
            super().__init__('InstanceDownload.qml', download_tab_properties(), parent)
            self.setObjectName('instance_download')
            self.scene = self.rootObject()
            self.step_titles = STEP_TITLES
            self._controller = DownloadTabController(auto_load_versions, self.scene, self, parent=self)

        def _controller_property(name):
            def getter(self):
                return getattr(self._controller, name)

            def setter(self, value):
                setattr(self._controller, name, value)

            return property(getter, setter)

        step = _controller_property('step')
        mc = _controller_property('mc')
        loader_key = _controller_property('loader_key')
        modrinth_loader = _controller_property('modrinth_loader')
        _expanded_loader = _controller_property('_expanded_loader')
        loader_versions = _controller_property('loader_versions')
        _build_selection = _controller_property('_build_selection')
        _loader_failures = _controller_property('_loader_failures')
        _loader_checking = _controller_property('_loader_checking')
        _api_versions = _controller_property('_api_versions')
        _api_selection = _controller_property('_api_selection')
        _mod_context = _controller_property('_mod_context')
        _mod_rows = _controller_property('_mod_rows')
        _async_cache = _controller_property('_async_cache')
        _async_tasks = _controller_property('_async_tasks')
        _async_inflight = _controller_property('_async_inflight')
        _import_cb = _controller_property('_import_cb')
        _start_cb = _controller_property('_start_cb')
        _auto_load_versions = _controller_property('_auto_load_versions')
        guide_widget = property(lambda self: self._controller.guide_widget)
        _map_host = property(lambda self: self._controller._map_host)
        del _controller_property

        @property
        def menu(self):
            return self._controller.menu

        @property
        def footer(self):
            return self._controller.footer

        @property
        def start_button(self):
            return self._controller.start_button

        @property
        def version_tree(self):
            return self._controller.version_tree

        @property
        def loader_form(self):
            return self._controller.loader_form

        @property
        def shader_panel(self):
            return self._controller.shader_panel

        @property
        def optimize_panel(self):
            return self._controller.optimize_panel

        @property
        def horizon_panel(self):
            return self._controller.horizon_panel

        @property
        def ai_pin_provider(self):
            return self._controller.ai_pin_provider

        @ai_pin_provider.setter
        def ai_pin_provider(self, value):
            self._controller.ai_pin_provider = value

        def _pin_at(self, pos):
            return self._controller._pin_at(pos)

        def _pin_section(self, pos):
            return self._controller._pin_section(pos)

        def _pin_version(self, pos):
            return self._controller._pin_version(pos)

        def guide_rect(self, name):
            return self._controller.guide_rect(name)

        def _on_start(self):
            return self._controller._on_start()

        def _bind_mod_panel(self, kind):
            return self._controller._bind_mod_panel(kind)

        def _load_tree(self):
            return self._controller._load_tree()

        def _fill_tree(self, manifest):
            return self._controller._fill_tree(manifest)

        def _on_version_selected(self, version):
            return self._controller._on_version_selected(version)

        def _switch_panel(self, row):
            return self._controller._switch_panel(row)

        def open_horizon(self, instance=None):
            return self._controller.open_horizon(instance)

        def _show_horizon(self, instance=None):
            return self._controller._show_horizon(instance)

        def horizon_install_finished(self, ok):
            return self._controller.horizon_install_finished(ok)

        def _async(self, *args):
            return self._controller._async_impl(*args)

        def _sync_loader_form(self):
            return self._controller._sync_loader_form()

        def _choose_build(self, index):
            return self._controller._choose_build(index)

        def _choose_api(self, index):
            return self._controller._choose_api(index)

        def _select_loader(self, key):
            return self._controller._select_loader(key)

        def _request_fabric_api(self):
            return self._controller._request_fabric_api()

        def _toggle_loader_versions(self, key):
            return self._controller._toggle_loader_versions(key)

        def _loader_versions_of(self, key: str, mc: str | None = None) -> list:
            return self._controller._loader_versions_of(key, mc)

        def _request_loader_versions(self, key=None):
            return self._controller._request_loader_versions(key)

        def _refresh_loader_cards(self):
            return self._controller._refresh_loader_cards_impl()

        def _request_shader(self):
            return self._controller._request_shader()

        def _request_optimize(self):
            return self._controller._request_optimize()

        def _load_mod_choices(self, kind, form, slugs, empty_hint):
            return self._controller._load_mod_choices(kind, form, slugs, empty_hint)

        def _selected_mod_versions(self, kind):
            return self._controller._selected_mod_versions(kind)

        def _update_ready(self):
            return self._controller._update_ready()

        def state(self) -> dict:
            return self._controller.state()

        def set_status(self, text: str):
            return self._controller.set_status(text)

        def set_progress(self, done: int, total: int):
            return self._controller.set_progress(done, total)

        def set_busy(self, busy: bool):
            return self._controller.set_busy(busy)

        def bind_start(self, callback):
            return self._controller.bind_start(callback)

        def bind_import(self, callback):
            return self._controller.bind_import(callback)

        def _on_import(self):
            return self._controller._on_import()
    globals()["DownloadTab"] = DownloadTab
    return DownloadTab
