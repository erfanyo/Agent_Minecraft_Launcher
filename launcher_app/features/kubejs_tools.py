# -*- coding: utf-8 -*-
'本体 KubeJS 工具：只读浏览脚本，定位客户端与服务端报错。'
FEATURE_ID = "kubejs_tools"
FEATURE_NAME = "KubeJS 工具"
FEATURE_DESCRIPTION = ("浏览 KubeJS 脚本并定位报错(只读)。"
                      "脚本报错会让服务端直接启动失败,这里可以跳到出错的那一行。")
FEATURE_VERSION = "1.0.0"
FEATURE_API_VERSION = 1

#: KubeJS 自身的 mod id 就是 kubejs。
WATCH_MODS = ("kubejs",)

import os


def build_view(root, kind):
    from launcher_app.ui.kubejs_viewer import KubejsViewer
    directory = os.path.join(root, 'kubejs')
    viewer = KubejsViewer(directory)
    viewer.set_log(_collect_log({'kind': kind, 'kubejs': directory}))
    return viewer


def build_controller(root, kind, scene):
    """Bind KubeJS controller to an existing KubeScripts.qml root in a shared scene."""
    from launcher_app.ui.kubejs_viewer import KubejsController
    directory = os.path.join(root, 'kubejs')
    controller = KubejsController(directory, scene)
    controller.set_log(_collect_log({'kind': kind, 'kubejs': directory}))
    return controller


def build_page(root, kind, create_page):
    """Create a KubeScripts.qml page inside a shared scene and attach its controller."""
    from launcher_app.ui.kubejs_viewer import kubejs_viewer_properties
    page = create_page("KubeScripts.qml", kubejs_viewer_properties())
    controller = build_controller(root, kind, page.rootObject())
    controller.setParent(page.rootObject())
    page._controller = controller
    return page


def build_scene(root, kind):
    """Describe the KubeJS page for shared scene hosts (instance details)."""
    from launcher_app.ui.kubejs_viewer import kubejs_viewer_properties
    from launcher_app.ui.quick_center import ScenePage
    return ScenePage("KubeScripts.qml", kubejs_viewer_properties(),
                     lambda scene, host: build_controller(root, kind, scene))


def register(api):
    api.register_instance_section(FEATURE_NAME, lambda ctx: build_scene(ctx.instance_dir, 'client'),
                                  watch_mods=WATCH_MODS)


def _collect_log(target) -> str:
    """尽量收集与目标相关的日志,供报错定位使用。

    客户端实例没有服务端那样的托管日志,退回读实例目录下的 logs;
    服务端读它的托管运行日志(最近几个)与 logs/latest.log。
    """
    import os

    root = os.path.dirname(target.get('kubejs') or '')
    chunks = []

    def tail(path, lines=1200):
        if not path or not os.path.isfile(path):
            return
        try:
            with open(path, encoding='utf-8', errors='replace') as stream:
                content = stream.read().splitlines()
        except OSError:
            return
        chunks.append('\n'.join(content[-lines:]))

    if target.get('kind') == 'server':
        runtime = os.path.join(root, '.amcl-runtime', 'logs')
        if os.path.isdir(runtime):
            try:
                files = [os.path.join(runtime, name)
                         for name in os.listdir(runtime) if name.endswith('.log')]
            except OSError:
                files = []
            files.sort(key=lambda path: os.path.getmtime(path), reverse=True)
            for path in files[:3]:
                tail(path)
    tail(os.path.join(root, 'logs', 'latest.log'))
    tail(os.path.join(root, 'logs', 'kubejs', 'server.log'))
    return '\n'.join(chunks)
