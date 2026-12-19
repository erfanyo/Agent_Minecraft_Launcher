"""The same cloud connection form is used during onboarding and in the assistant."""
from PySide6.QtCore import QObject, Signal
from launcher_app.ai.assistant_defaults import _CLOUD_PROVIDERS
from launcher_app.core.i18n import t
from launcher_app.core.background_tasks import BackgroundTask
from launcher_app.ui.workspace.quick_dialog import QuickDialog

DEFAULTS = {
    "deepseek": ("https://api.deepseek.com/v1", "deepseek-flash"),
    "mimo": ("https://api.xiaomimimo.com/v1", "mimo-v2.6-pro"),
    "openrouter": ("https://openrouter.ai/api/v1", "openrouter/free"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai", "gemini-3.7-flash"),
    "groq": ("https://api.groq.com/openai/v1", "openai/gpt-oss-20b"),
    "cerebras": ("https://api.cerebras.ai/v1", "gpt-oss-120b"),
    "siliconflow": ("https://api.siliconflow.cn/v1", "deepseek-ai/DeepSeek-V4-Flash"),
    "zhipu": ("https://open.bigmodel.cn/api/paas/v4", "glm-4.7-flash"),
    "dashscope": ("https://dashscope.aliyuncs.com/compatible-mode/v1", "qwen-plus"),
}


def properties(settings):
    pid = settings.get("ai_cloud_provider", "siliconflow")
    choices = [{"key": value, "label": t(name)} for name, value in _CLOUD_PROVIDERS]
    if not any(row["key"] == pid for row in choices):
        choices.append({"key": pid, "label": (settings.get("ai_model_providers") or {}).get(pid, {}).get("name") or pid})
    base, model = DEFAULTS.get(pid, ("", ""))
    return {"providers": choices, "provider": pid, "baseUrlText": settings.get("ai_cloud_base_url", base),
            "modelName": settings.get("ai_cloud_model", model),
            "keyText": (settings.get("ai_cloud_api_keys") or {}).get(pid, settings.get("ai_cloud_api_key", "")),
            "labels": {k: t(v) for k, v in {
                "provider": "服务商", "base": "API 地址", "key": "API 密钥", "model": "模型", "close": "关闭",
                "fetch": "获取可用模型", "fetching": "正在获取…", "search": "输入关键字搜索模型…",
                "fetchHint": "用当前地址和密钥查询该服务商的模型列表（不发送推理请求），结果可下拉选择",
                "mimoHint": "填写 Xiaomi MiMo 按量 API Key（sk-）；Token Plan 额度不适用于本启动器。",
                "hint": '选型提示：一般<b>模型越大越强、越新越强</b>。但<b>比 DeepSeek-V4-Flash 更大基本没必要</b>——价格涨得快，对启动器场景已属过剩。<br>免费档（Qwen3-8B、R1-Distill-7B 等）只有小模型水平，<b>复杂推理、多步规划、模糊指令都不够用</b>，适合先试水。',
                "autosave": "改动会自动保存,无需点保存。",
            }.items()}}


class ConnectionForm(QObject):
    changed = Signal()

    def __init__(self, parent, settings, root=None):
        super().__init__(parent)
        self.root = root if root is not None else parent.rootObject()
        self.root.selectProvider.connect(self.select)
        self.root.edited.connect(self.changed)
        self.root.fetch.connect(self.fetch)
        self.load(settings)

    def load(self, settings):
        """Refresh the shared scene after external settings-page edits."""
        self.keys = dict(settings.get("ai_cloud_api_keys") or {})
        self.endpoints = dict(DEFAULTS)
        for pid, data in (settings.get("ai_model_providers") or {}).items():
            rows = data.get("models") or []
            self.endpoints[pid] = data.get("base_url") or "", rows[0].get("id", "") if rows else ""
        for key, value in properties(settings).items():
            self.root.setProperty(key, value)
        self.root.setProperty("remoteModels", [])
        self.root.setProperty("message", "")

    def select(self, pid):
        old = self.root.property("provider")
        self.keys[old] = self.root.property("keyText").strip()
        self.endpoints[old] = self.root.property("baseUrlText"), self.root.property("modelName")
        base, model = self.endpoints.get(pid, ("", ""))
        for prop, value in (("provider", pid), ("baseUrlText", base), ("modelName", model),
                            ("keyText", self.keys.get(pid, "")), ("remoteModels", []), ("message", "")):
            self.root.setProperty(prop, value)
        self.changed.emit()

    def endpoint(self):
        return tuple(self.root.property(field).strip() for field in ("baseUrlText", "keyText"))

    def fetch(self):
        from launcher_app.ai.ai_model_list import fetch_models
        if self.root.property("fetching"):
            return
        endpoint = self.endpoint()
        pid = self.root.property("provider")
        self.root.setProperty("fetching", True)
        self.root.setProperty("message", "")
        task = BackgroundTask(lambda _: fetch_models(*endpoint), self)
        def result(prop, value):
            if self.endpoint() == endpoint and self.root.property("provider") == pid:
                self.root.setProperty(prop, value)
        task.succeeded.connect(lambda names: result("remoteModels", names or []))
        task.failed.connect(lambda message: result("message", message))
        task.finished.connect(lambda: self.root.setProperty("fetching", False))
        task.finished.connect(task.deleteLater)
        task.start()

    def values(self):
        pid = self.root.property("provider")
        base, key = self.endpoint()
        model = self.root.property("modelName").strip()
        self.keys[pid] = key
        return dict(ai_configured=bool(key), ai_cloud_provider=pid, ai_cloud_base_url=base, ai_cloud_api_key=key,
                    ai_cloud_api_keys=dict(self.keys), ai_cloud_model=model, ai_source="cloud", ai_strategy="cloud_first",
                    ai_provider=pid, ai_base_url=base, ai_api_key=key, ai_model=model)


class AISettingsDialog(QuickDialog):
    def __init__(self, settings, parent=None, autosave=None):
        super().__init__(parent, "AIConnection.qml", t("AI 助手设置"), (540, 580),
                         dict(properties(settings), dialogMode=True))
        self.settings = dict(settings)
        self.form = ConnectionForm(self, settings)
        def save():
            self.settings.update(self.form.values())
            if autosave:
                autosave(self.settings)
        self.form.changed.connect(save)
        self.visibleChanged.connect(lambda visible: None if visible else save())


def __getattr__(name):
    if name != 'AIQuickSettingsForm':
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_surface import QuickSurface

    class AIQuickSettingsForm(QuickSurface):
        valuesChanged = Signal()

        def __init__(self, settings, parent=None):
            super().__init__("AIConnection.qml", properties(settings), parent)
            self.setProperty("ai_pin_sensitive", True)
            self.setMinimumHeight(220)
            self.form = ConnectionForm(self, settings)
            self.form.changed.connect(self.valuesChanged)

        def values(self):
            return self.form.values()
    globals()['AIQuickSettingsForm'] = AIQuickSettingsForm
    return AIQuickSettingsForm
