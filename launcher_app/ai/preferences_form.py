"""Qt Quick controls for all assistant preferences and maintenance actions."""
from PySide6.QtCore import QObject, QSize, Signal

from launcher_app.ai.ai_actions import PERMISSIONS
from launcher_app.core.background_tasks import BackgroundTask
from launcher_app.core.i18n import t


def _integer(settings, key, default):
    """Preserve zero, which is meaningful for quota and cooldown settings."""
    try:
        return int(settings.get(key, default))
    except (TypeError, ValueError):
        return default


def _selection_key(selection):
    selection = selection or {}
    kind, model = selection.get("kind", ""), selection.get("model", "")
    if kind not in ("builtin", "api") or not model:
        return ""
    return f"{kind}:{selection.get('provider', '')}:{model}"


def _selection_row(selection):
    selection = dict(selection or {})
    key = _selection_key(selection)
    if not key:
        return None
    if selection.get("kind") == "builtin":
        from launcher_app.ai.model_registry import RESOURCES
        name = RESOURCES.get(selection.get("model"), {}).get("name", selection.get("model", ""))
        label = t("内置 · ") + name
    else:
        from launcher_app.ai.model_cards import _provider_label
        label = (_provider_label(selection.get("provider", "")) + " · " + selection.get("model", ""))
    return dict(selection, key=key, label=label)


def translation_model_options(settings):
    """Flatten downloaded built-ins and configured API catalogues for KeyPicker."""
    rows = []
    from launcher_app.ai.model_registry import RESOURCES, is_downloaded
    for model, resource in RESOURCES.items():
        if is_downloaded(model):
            rows.append({"key": _selection_key({"kind": "builtin", "model": model}),
                         "kind": "builtin", "provider": "", "model": model,
                         "label": t("内置 · ") + resource.get("name", model)})
    providers = dict(settings.get("ai_model_providers") or {})
    pid = settings.get("ai_cloud_provider", "")
    if pid and pid not in providers:
        providers[pid] = {
            "base_url": settings.get("ai_cloud_base_url", ""),
            "models": (settings.get("ai_cloud_models") or {}).get(pid) or
                      [{"id": settings.get("ai_cloud_model", "")}],
        }
    if settings.get("ai_local_mode") in ("ollama", "lmstudio"):
        pid = settings["ai_local_mode"]
        providers.setdefault(pid, {
            "base_url": settings.get("ai_local_endpoint") or
                        ("http://127.0.0.1:11434/v1" if pid == "ollama" else "http://127.0.0.1:1234/v1"),
            "models": [{"id": settings.get("ai_external_model", "")}],
        })
    from launcher_app.ai.model_cards import _provider_label
    for provider, data in providers.items():
        if not data.get("base_url"):
            continue
        for item in data.get("models") or []:
            if not isinstance(item, dict) or not item.get("id"):
                continue
            model = item["id"]
            selection = {"kind": "api", "provider": provider, "model": model}
            rows.append(dict(selection, key=_selection_key(selection),
                             label=_provider_label(provider) + " · " + (item.get("name") or model)))
    return rows


def _translation_rows(settings, selection=None):
    rows = translation_model_options(settings)
    selected = _selection_row(settings.get("ai_mod_translate_selection") if selection is None else selection)
    if selected and selected["key"] not in {row["key"] for row in rows}:
        rows.insert(0, selected)
    return [{"key": "", "kind": "", "provider": "", "model": "",
             "label": t("选择翻译模型")}] + rows


def preference_properties(settings, model_settings=None):
    strategy = settings.get("ai_strategy") or (
        "local_first" if settings.get("ai_source") == "local" else "cloud_first")
    if strategy not in ("local_first", "cloud_first", "hybrid"):
        strategy = "local_first"
    permission = settings.get("ai_permission", "launcher_write")
    if permission not in dict((value, label) for label, value in PERMISSIONS):
        permission = "launcher_write"
    labels = {
        "strategy": "模型使用策略", "permission": "文件权限",
        "vision": "允许发送图片", "visionHint": "需要当前模型本身支持看图；不受支持的模型可能拒绝请求。",
        "common": "权限与上下文", "game": "游戏内 AI", "inGame": "开启游戏内 AI",
        "inGameHint": "在游戏聊天中输入 /ai 调用启动器 AI；只有从启动器启动游戏才会接入。",
        "details": "了解游戏内 AI 的额度与权限", "hideDetails": "收起额度与权限说明",
        "explanation": "云端／混合模式可以执行游戏指令，本地模型仅用于纯对话。\n每日额度和每玩家冷却可保护 API 额度；多人联机时建议不要设为不限。",
        "quota": "每日额度（次数，0=不限）", "cooldown": "每玩家冷却（秒，0=不限制）",
        "exempt": "豁免额度的服主／管理员（逗号分隔，留空=无）",
        "strategyHint": "本地优先：简单操作使用本地模型；云端优先：使用云端模型；混合：按规则分流并复核。",
        "permissionHint": "工作区可写允许 AI 修改启动器程序，选择时需要再次确认。",
        "permissionConfirm": "允许", "permissionCancel": "取消",
        "translation": "资源描述翻译", "modTranslate": "Mod 描述 AI 翻译",
        "modTranslateHint": "将英文描述翻译成中文；内置模型下载后置顶显示，其他模型来自已配置的 API 供应商。",
        "translationModel": "翻译来源", "noTranslationModels": "请先下载内置模型或配置 API 模型",
        "logs": "运行记录与自动回收", "cloudToolLog": "记录云端 AI 工具调用",
        "cloudToolLogHint": "记录用户请求、工具参数、工具结果和最终回复；仅保存在本机，API 密钥会脱敏。",
        "autoCleanup": "自动回收旧运行日志", "retentionDays": "保留时间（天）", "retentionMb": "容量上限（MB）",
        "retentionHint": "超期或超出容量时，优先删除最旧的已结束运行日志。运行中、记录不完整的任务会保留；不清理聊天存档、备份或回滚记录。清理后无法恢复原始运行过程。",
        "cleanup": "立即按规则清理", "cleaning": "正在检查旧运行日志…",
        "web": "公开网页访问", "webDomains": "公开网页允许的域名（逗号分隔）",
        "webHint": "允许域名及其子域名；仅匿名读取公开网页，不接入内网或浏览器账号。只添加你信任的站点。",
        "guide": "使用说明",
        "guideText": "· 云/本地两块分开配：顶部选「当前使用（AI 策略）」哪档，AI 对话就走哪边；\n· 本地是小模型：适合直白指令，模糊需求与复杂工具选择建议配置云端模型；\n· 发图片（多模态）：只有所选模型本身会看图才有效，内置本地模型自动关闭。",
    }
    return {
        "strategies": [{"key": key, "label": t(label)} for key, label in (
            ("local_first", "本地优先"), ("cloud_first", "云端优先"), ("hybrid", "混合"))],
        "permissions": [{"key": value, "label": t(label)} for label, value in PERMISSIONS],
        "strategy": strategy, "permission": permission,
        "vision": bool(settings.get("ai_multimodal", False)),
        "inGame": str(settings.get("ai_in_game", "off") or "off").strip().lower() not in ("", "off"),
        "quota": max(0, min(100000, _integer(settings, "ai_in_game_quota", 50))),
        "cooldown": max(0, min(3600, _integer(settings, "ai_in_game_cool", 5))),
        "quotaExempt": str(settings.get("ai_in_game_quota_exempt", "") or ""),
        "translationEnabled": bool(settings.get("ai_mod_translate", True)),
        "translationModels": _translation_rows(
            model_settings or settings, settings.get("ai_mod_translate_selection")),
        "translationKey": _selection_key(settings.get("ai_mod_translate_selection")),
        "cloudToolLog": bool(settings.get("ai_cloud_tool_log", True)),
        "autoCleanup": bool(settings.get("ai_run_log_auto_cleanup", True)),
        "retentionDays": max(1, min(3650, _integer(settings, "ai_run_log_retention_days", 30))),
        "retentionMb": max(1, min(102400, _integer(settings, "ai_run_log_max_mb", 100))),
        "webDomains": str(settings.get("ai_web_allowed_domains", "bilibili.com,b23.tv") or ""),
        "cleanupRunning": False, "cleanupStatus": "",
        "labels": {key: t(value) for key, value in labels.items()},
    }


class AISettingsController(QObject):
    """Embedded AI-preferences controller for an existing AIPreferences.qml root.

    ``host`` is the QWidget used for modal prompts, file pickers, background
    task ownership and antivirus notices (the standalone wrapper itself, or
    SettingsCenter when embedded in the shared scene).
    """

    changed = Signal()

    def __init__(self, settings, form_root, host, *, model_settings=None):
        super().__init__(host if isinstance(host, QObject) else None)
        self._settings = settings
        self._model_settings = model_settings
        self.form = form_root
        self.host = host
        self.form.edited.connect(self.changed)
        self.form.permissionRequested.connect(self._confirm_permission)
        self.form.permissionConfirmed.connect(self._confirm_permission_allowed)
        self.form.translationModelsRequested.connect(self._refresh_translation_models)
        self.form.cleanupRequested.connect(self.cleanup)

    def rootObject(self):
        return self.form

    def _confirm_permission(self, value):
        if value == self.form.property("permission"):
            return
        if value == "workspace_write":
            plain = self._settings.get("ai_response_style", "plain") == "plain"
            caption = "允许 AI 修改启动器程序？" if plain else "🛡️ 确认给 AI「工作区可写」权限?"
            disclaimer = (("修游戏、装 Mod 和改游戏设置不需要这个权限。\n\n"
                           "开启后，AI 还可以修改启动器功能和插件。只有你打算让 AI 改启动器本身时才建议开启。\n\n"
                           "是否允许？") if plain else
                          ("【免责声明】\n一旦开启，AI 就能在启动器程序、设置和游戏目录内创建、修改或删除文件。\n\n"
                           "可能涉及插件、源码和存档；需要稳妥时可切回只读。\n\n确定要开启吗？"))
            self._pending_permission = value
            self.form.setProperty("permissionConfirmMessage", caption + "\n\n" + disclaimer)
            self.form.setProperty("permissionConfirmPending", True)
            return
        self._pending_permission = None
        self.form.setProperty("permissionConfirmPending", False)
        self._set_permission(value)

    def _confirm_permission_allowed(self):
        self.form.setProperty("permissionConfirmPending", False)
        value = getattr(self, "_pending_permission", None)
        self._pending_permission = None
        if value:
            self._set_permission(value)

    def _set_permission(self, value):
        self.form.setProperty("permission", value)
        self.changed.emit()

    def _refresh_translation_models(self):
        settings = self._model_settings() if callable(self._model_settings) else self._model_settings
        settings = settings or self._settings
        selection = self.values()["ai_mod_translate_selection"]
        self.form.setProperty("translationModels", _translation_rows(settings, selection))

    def cleanup(self):
        if self.form.property("cleanupRunning"):
            return
        from launcher_app.ai.run_retention import cleanup_run_logs, cleanup_message
        from paths import data_dir
        settings = self.values()
        directory = data_dir("ai_runs")
        self.form.setProperty("cleanupRunning", True)
        self.form.setProperty("cleanupStatus", t("正在检查旧运行日志…"))
        task = BackgroundTask(lambda current: cleanup_run_logs(settings, directory), self.host)
        self._cleanup_task = task
        task.succeeded.connect(lambda result: self.form.setProperty("cleanupStatus", cleanup_message(result)))
        task.failed.connect(lambda error: self.form.setProperty("cleanupStatus", t("清理未完成：") + error))
        task.finished.connect(lambda: self.form.setProperty("cleanupRunning", False))
        task.start()

    def values(self):
        """Export only fields owned here; never overwrite hidden connection state."""
        key = self.form.property("translationKey")
        selected = next((dict(row) for row in self.form.property("translationModels")
                         if row.get("key") == key and key), {})
        selected.pop("key", None)
        selected.pop("label", None)
        return {
            "ai_strategy": self.form.property("strategy"),
            "ai_permission": self.form.property("permission"),
            "ai_response_style": self._settings.get("ai_response_style", "plain"),
            "ai_multimodal": bool(self.form.property("vision")),
            "ai_in_game": "on" if self.form.property("inGame") else "off",
            "ai_in_game_quota": int(self.form.property("quota")),
            "ai_in_game_cool": int(self.form.property("cooldown")),
            "ai_in_game_quota_exempt": self.form.property("quotaExempt").strip(),
            "ai_mod_translate": bool(self.form.property("translationEnabled")),
            "ai_mod_translate_selection": selected,
            "ai_cloud_tool_log": bool(self.form.property("cloudToolLog")),
            "ai_run_log_auto_cleanup": bool(self.form.property("autoCleanup")),
            "ai_run_log_retention_days": int(self.form.property("retentionDays")),
            "ai_run_log_max_mb": int(self.form.property("retentionMb")),
            "ai_web_allowed_domains": self.form.property("webDomains").strip(),
        }




def __getattr__(name):
    # The QuickSurface wrapper is legacy/test-only; production reads properties/controllers.
    if name != "AISettingsForm":
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_surface import QuickSurface

    class AISettingsForm(QuickSurface):
        """Standalone QuickSurface wrapper; keeps the legacy widget page API."""

        changed = Signal()

        def __init__(self, settings, parent=None, *, model_settings=None):
            self._settings = settings
            self._model_settings = model_settings
            initial_settings = model_settings() if callable(model_settings) else model_settings
            super().__init__("AIPreferences.qml", preference_properties(settings, initial_settings), parent)
            self.form = self.rootObject()
            self._controller = AISettingsController(settings, self.form, self, model_settings=model_settings)
            self._controller.changed.connect(self.changed)
            policy = self.sizePolicy()
            policy.setHorizontalPolicy(type(policy).Policy.Expanding)
            policy.setVerticalPolicy(type(policy).Policy.Expanding)
            self.setSizePolicy(policy)
            self.form.contentHeightChanged.connect(self.updateGeometry)
            self.updateGeometry()

        def sizeHint(self):
            return QSize(520, max(240, int(self.form.property("contentHeight")) + 32))

        def rootObject(self):
            controller = getattr(self, "_controller", None)
            return controller.rootObject() if controller is not None else super().rootObject()

        @property
        def _cleanup_task(self):
            return getattr(self._controller, "_cleanup_task", None)

        @_cleanup_task.setter
        def _cleanup_task(self, value):
            self._controller._cleanup_task = value

        def _confirm_permission(self, value):
            return self._controller._confirm_permission(value)

        def _refresh_translation_models(self):
            return self._controller._refresh_translation_models()

        def cleanup(self):
            return self._controller.cleanup()

        def values(self):
            return self._controller.values()
    globals()["AISettingsForm"] = AISettingsForm
    return AISettingsForm
