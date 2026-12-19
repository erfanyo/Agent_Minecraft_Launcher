"""Instance maintenance UI; all writes run through the same service as AI tools."""
from launcher_app.ui.dialog_buttons import StandardButton
from launcher_app.core.i18n import t
from launcher_app.ui.ui_notifications import inline_notice, inline_warning, action_question
from launcher_app.core.background_tasks import BackgroundTask

DESCRIPTIONS = {
    'repair_core': '重新安装当前游戏版本及当前加载器，备份并替换实例核心。存档、Mod 和配置保留。',
    'complete_files': '校验并补全游戏客户端、依赖库和资源文件。不负责重新下载第三方 Mod。',
    'reset': '备份并移走 launch_options.json、options.txt、optionsof.txt，让游戏重新生成默认设置。存档、Mod 和 Mod 配置保留。',
    'modify': '替换游戏版本或加载器并备份原核心。Mod 不会自动升级。旧存档在新版本中打开后可能无法降级，请先备份存档。',
}


def run(owner, action, **kwargs):
    from launcher_app.instances.instance_maintenance import perform, imported
    confirmed = kwargs.pop('_confirmed', False)
    if getattr(owner, '_maintenance_task', None) and owner._maintenance_task.is_running:
        inline_notice(owner, t('实例维护'), t('已有维护任务正在执行。'))
        return
    instance, root = owner.inst_id, owner.game_dir
    note = DESCRIPTIONS[action]
    if action == 'modify':
        note += f"\n目标：Minecraft {kwargs['version']} / {kwargs['loader'] or '原版'} {kwargs['loader_version'] or ''}"
        note += '\n如果这是导入的整合包，请三思：版本、加载器、脚本和 Mod 往往是配套的，改动后可能无法启动。'
        if imported(owner.inst_dir):
            note += '\n已检测到整合包来源标记，建议先导出备份。'
    if not confirmed:
        title = t('确认实例维护')
        message = t('实例：{v0}\n').format(v0=(instance)) + note
        ask_inline = getattr(owner, '_show_maintenance_confirm', None)
        if callable(ask_inline) and ask_inline(
                f"{title}\n\n{message}",
                lambda: run(owner, action, _confirmed=True, **kwargs)):
            return
        if action_question(owner, title, message,
                           StandardButton.Yes | StandardButton.No,
                           StandardButton.Yes) != StandardButton.Yes:
            return
    task = BackgroundTask(lambda current: perform(root, instance, action, status=current.report_status, **kwargs), owner)
    owner._maintenance_task = task
    task.status.connect(lambda text: owner.status_msg(text))
    def complete(result):
        inline_notice(owner, t('实例维护完成'), str(result))
        if owner.inst_id == instance and owner.game_dir == root:
            from launcher_app.instances.instances import scan_instances
            info = next((item for item in scan_instances(root) if item['id'] == instance), None)
            if info:
                owner.set_instance(info, root, force=True)
        window = owner.window()
        if hasattr(window, 'load_versions'):
            window.load_versions()
    task.succeeded.connect(complete)
    task.failed.connect(lambda error: inline_warning(owner, t('实例维护未完成'), str(error)))
    task.start()


def overview_actions():
    return [{"key": key, "label": t(label), "description": t(DESCRIPTIONS[key])}
            for key, label in (("repair_core", "修补核心"), ("complete_files", "补全文件"), ("reset", "重置"))]


def modify_properties(owner) -> dict:
    """Initial properties for InstanceModify.qml (shared scene and modify_page)."""
    loaders = [{"key": key, "label": t(label)} for key, label in
               (("", "原版"), ("forge", "Forge"), ("fabric", "Fabric"), ("neoforge", "NeoForge"))]
    current = owner._inst_loader or ""
    return {
        "version": owner._inst_base, "loader": current if current in {row["key"] for row in loaders} else "",
        "loaders": loaders, "labels": {
            "info": t("更改游戏版本或加载器\n建议先在“备份·存档”备份。导入整合包请三思：Mod、配置和脚本可能不兼容新版本。"),
            "version": t("Minecraft 版本"), "loader": t("加载器"),
            "build": t("加载器版本，留空由安装器选择"), "install": t("安装并修改此实例"),
        },
    }


def connect_modify(owner, root):
    """Bind an existing InstanceModify.qml root to the shared maintenance flow."""
    root.install.connect(lambda version, loader, build: run(
        owner, "modify", version=version, loader=loader, loader_version=build))
    return root


def modify_page(owner):
    from launcher_app.ui.workspace.quick_surface import QuickSurface
    page = QuickSurface("InstanceModify.qml", modify_properties(owner))
    connect_modify(owner, page.rootObject())
    return page
