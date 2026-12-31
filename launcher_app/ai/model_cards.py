# -*- coding: utf-8 -*-
"""模型卡片面板(DSH 风格)——前端组件,纯 Qt,不碰后端路由。

参考 DeepSeek Harness 的模型管理卡片:
  · 顶部一排卡片,每张 = 一个模型服务商/内置模型;
  · 卡片头:名称 + 状态圆点 + 「编辑」「删除」;
  · 点卡片展开:API 密钥 / (折叠)自定义设置 → API 地址 / 模型目录(多行 id+显示名+删);
  · 底部「+ 添加模型」;内置模型卡片展开内容不同(下载状态 + 下载按钮 + 推理后端)。

数据契约(与 assistant/settings 现有字段对齐,不改后端路由):
  ai_cloud_provider / ai_cloud_base_url / ai_cloud_api_key / ai_cloud_model  仍为「当前生效」;
  ai_cloud_models: {provider_id: [{"id":..., "name":...}, ...]}  每个服务商的模型目录;
  ai_cloud_api_keys: {provider_id: key}  已存的各服务商密钥;
  内置:ai_local_model(固定内置 id)。
仅前端渲染与编辑,变化通过 values() 导出为设置字段。

供共享 QML 场景使用时可只取 `model_sources_properties()` 建根对象,再挂
`ModelCardsController`;`ModelCardsPanel` 是保留给独立页面/旧调用方的 QuickSurface 包装。
"""
from launcher_app.core.i18n import t
from copy import deepcopy
import math
from uuid import uuid4
from PySide6.QtCore import QObject, Signal
from launcher_app.core.background_tasks import BackgroundTask


def _provider_label(pid: str) -> str:
    try:
        from launcher_app.ai.assistant_defaults import _CLOUD_PROVIDERS
        for label, value in _CLOUD_PROVIDERS:
            if value == pid:
                return label
    except Exception:
        pass
    return pid


def _default_models(pid: str) -> list:
    """各服务商的默认模型目录(id, 显示名);没有就空。"""
    presets = {
        # 硅基流动:模型多,预置几档供摸索。显示名里直接写明定位,省得用户逐个试。
        # 规律:越大越强(但超过 DeepSeek-V4-Flash 基本没必要)、越新越强。
        "siliconflow": [
            ("deepseek-ai/DeepSeek-V4-Flash", "DeepSeek-V4-Flash(推荐:便宜、1M 上下文)"),
            ("nex-agi/Nex-N2-Pro", "Nex-N2-Pro(免费:397B MoE,工具调用强)"),
            ("Qwen/Qwen3-8B", "Qwen3-8B(免费但小:复杂/多步任务不够用)"),
            ("Qwen/Qwen3.6-35B-A3B", "Qwen3.6-35B-A3B(中等:35B MoE 仅激活 3B,快)"),
            ("Qwen/Qwen3.5-27B", "Qwen3.5-27B(小模型档)"),
            ("deepseek-ai/DeepSeek-R1-Distill-Qwen-7B", "R1-Distill-Qwen-7B(免费:推理蒸馏)"),
        ],
        "deepseek": [("deepseek-flash", "DeepSeek Flash"), ("deepseek-v4-pro", "DeepSeek V4 Pro")],
        "mimo": [("mimo-v2.6-flash", "MiMo-V2.6-Flash"),
                 ("mimo-v2.6-pro", "MiMo-V2.6-Pro"),
                 ("mimo-v2.6-pro-ultraspeed", "MiMo-V2.6-Pro-UltraSpeed")],
        "zhipu": [("glm-4.7-flash", "GLM-4.7-Flash"), ("glm-4.7", "GLM-4.7")],
        "openrouter": [("openrouter/auto", "Auto Router")],
        "gemini": [("gemini-3.7-flash", "Gemini-3.7-Flash")],
        "dashscope": [("qwen-plus", "Qwen-Plus")],
    }
    return [{"id": i, "name": n} for i, n in presets.get(pid, [])]


def fetch_names(base_url: str, api_key: str) -> list:
    """后台线程里查询 /models(模块级函数,便于 BackgroundTask 调用)。"""
    from launcher_app.ai.ai_model_list import fetch_models
    return fetch_models(base_url, api_key)


def _token_count(value) -> int:
    """Parse plain token counts as well as compact forms like 128K / 1M."""
    if isinstance(value, bool) or value is None:
        return 0
    if isinstance(value, (int, float)):
        number = float(value)
    else:
        text = str(value).strip().lower().replace(',', '').replace('_', '')
        if not text:
            return 0
        scale = 1
        if text.endswith('k'):
            scale, text = 1000, text[:-1].strip()
        elif text.endswith('m'):
            scale, text = 1_000_000, text[:-1].strip()
        try:
            number = float(text) * scale
        except ValueError:
            return 0
    if not math.isfinite(number) or number < 0:
        return 0
    return min(int(number), 1_000_000_000)


def _input_modalities(value) -> list:
    if hasattr(value, 'toVariant'):
        value = value.toVariant()
    if isinstance(value, str):
        value = value.replace(';', ',').split(',')
    if not isinstance(value, (list, tuple, set)):
        return []
    allowed = {str(item).strip().casefold() for item in value}
    return [name for name in ('text', 'image') if name in allowed]


def _default_modalities(pid: str, model_id: str) -> list:
    try:
        from launcher_app.ai.assistant_ui import model_supports_vision
        return ['text', 'image'] if model_supports_vision(pid, model_id) is True else ['text']
    except Exception:
        return ['text']


def _normalized_model(pid: str, row) -> dict | None:
    if not isinstance(row, dict):
        return None
    model_id = str(row.get('id') or '')
    raw_modalities = row.get('input_modalities')
    return {
        'id': model_id,
        'name': str(row.get('name') or ''),
        'context_window': _token_count(row.get('context_window')),
        'max_output_tokens': _token_count(row.get('max_output_tokens')),
        'input_modalities': (_input_modalities(raw_modalities) if raw_modalities is not None
                             else _default_modalities(pid, model_id)),
    }


def _profile(pid, data):
    models = []
    for row in data.get("models", _default_models(pid)) or []:
        item = _normalized_model(pid, row)
        if item is not None:
            models.append(item)
    return {**deepcopy(data), "name": str(data.get("name") or ""), "api_key": str(data.get("api_key") or ""),
            "base_url": str(data.get("base_url") or ""), "models": models}


def _initial_state(settings):
    """Reconstruct profiles and expanded cards exactly as the legacy panel did."""
    providers = settings.get("ai_model_providers")
    active = settings.get("ai_cloud_provider") or "deepseek"
    if not providers:
        providers = {active: {"base_url": settings.get("ai_cloud_base_url", ""),
                             "api_key": (settings.get("ai_cloud_api_keys") or {}).get(active, settings.get("ai_cloud_api_key", "")),
                             "models": (settings.get("ai_cloud_models") or {}).get(active) or _default_models(active)}}
    profiles = {pid: _profile(pid, data) for pid, data in providers.items()}
    expanded = {active} if not settings.get("ai_model_providers") else set()
    return profiles, expanded


def _rows_for(profiles, expanded, reachable=None):
    return [dict(data, pid=pid, expanded=pid in expanded,
                 reachable=bool((reachable or {}).get(pid)),
                 label=t("自定义") if pid.startswith("custom") else t(_provider_label(pid)))
            for pid, data in profiles.items()]


def model_sources_properties(settings) -> dict:
    """Initial properties for ModelSources.qml (shared by shared scene and wrapper)."""
    from launcher_app.ai.assistant_defaults import _CLOUD_PROVIDERS, LOCAL_MODEL_ID
    from launcher_app.ai import model_registry
    from launcher_app.ai.local_ai import PINNED_RUNTIME_VERSION, runtime_available
    settings = settings or {}
    profiles, expanded = _initial_state(settings)
    labels = {"builtin": "内置模型", "fold": "收起", "edit": "编辑", "backend": "推理后端:", "download": "下载模型",
              "autoDownload": "自动下载本地 AI 组件",
              "autoDownloadHint": f"首次使用内置模型时，后台自动下载固定版本（llama.cpp {PINNED_RUNTIME_VERSION} + Qwen3.5-0.8B xLAM）；不自动升级，日后可手动更新或改用 LM Studio。",
              "builtinHelp": "内置离线小模型:适合基础问答与直白指令;模糊/复杂任务建议用 API 模型。",
              "add": "+ 添加模型", "remove": "删除", "name": "来源名称，例如：本机 Bonsai", "key": "API 密钥",
              "advanced": "自定义设置  ▾", "foldAdvanced": "自定义设置  ▴", "base": "API 地址",
              "catalog": "模型目录", "reset": "恢复默认模型", "fetch": "获取可用模型", "fetching": "正在获取…",
               "search": "搜索模型…", "id": "模型 id", "display": "显示名",
               "available": "模型可用", "unreachable": "未联通；展开卡片或点「获取可用模型」检测",
               "pending": "待配置", "contextLength": "上下文长度", "contextPlaceholder": "如 128000 / 128K",
               "maxOutput": "最大输出 token 数", "maxOutputPlaceholder": "如 8192 / 8K",
               "inputModalities": "输入模态", "textInput": "文本", "imageInput": "图片",
               "help": "· 每张卡片 = 一个模型来源;点「编辑」展开配置 API 密钥 / 模型目录;\n· 「内置」卡片是启动器自带的离线小模型,展开内容为下载状态与推理后端;\n· 「+ 添加模型」可新增服务商(DeepSeek、Ollama、LM Studio、自定义等)。"}
    gpu = settings.get("ai_local_gpu", "auto")
    ready = model_registry.is_downloaded(LOCAL_MODEL_ID) and runtime_available()
    return {
        "labels": {key: t(text) for key, text in labels.items()} | {"gpus": [
            {"key": key, "label": t(text)} for key, text in (("auto", "自动(优先 Vulkan)"), ("cpu", "仅 CPU"), ("vulkan", "Vulkan GPU"))]},
        "gpu": gpu if gpu in ("auto", "cpu", "vulkan") else "auto",
        "autoDownload": bool(settings.get("ai_local_auto_download", True)),
        "builtinStatus": t("内置模型:") + (t("✅ 已下载") if ready else t("未下载(约500MB,可点下载获取)")),
        "providers": _rows_for(profiles, expanded),
        "providerTypes": [{"key": pid, "label": name} for name, pid in _CLOUD_PROVIDERS],
    }


class ModelCardsController(QObject):
    """Embedded model-sources controller; root is an existing ModelSources.qml object."""

    changed = Signal()

    def __init__(self, settings, root, parent=None):
        super().__init__(parent)
        self.root = root
        self._settings = dict(settings)
        self._fetches = {}
        self._probes = {}
        self._reachable = {}
        self.profiles, self._expanded = _initial_state(settings)
        self.root.changeGpu.connect(lambda _: self.changed.emit())
        self.root.autoDownloadChanged.connect(lambda *_: self.changed.emit())
        self.root.addProvider.connect(self.add_provider)
        self.root.removeProvider.connect(self.remove_provider)
        self.root.editProvider.connect(self.edit_provider)
        self.root.expandedProvider.connect(self.toggle_expanded)
        self.root.editRow.connect(self.edit_row)
        self.root.rowsAction.connect(self.rows_action)
        self.root.download.connect(self.download_builtin)

    def rootObject(self):
        return self.root

    def _rows(self):
        return _rows_for(self.profiles, self._expanded, self._reachable)

    def _mark_reachable(self, pid, reachable, message=""):
        if pid not in self.profiles:
            return
        self._reachable[pid] = bool(reachable)
        self.root.providerStatus.emit(pid, bool(reachable), message or "")

    def check_provider(self, pid):
        """Probe /models in the background and emit the green/red dot state."""
        profile = self.profiles.get(pid)
        if profile is None:
            return
        base, key = profile["base_url"].strip(), profile["api_key"].strip()
        if not base:
            self._mark_reachable(pid, False, t("请先在「自定义设置」里填写 API 地址。"))
            return
        if pid in self._fetches or pid in self._probes:
            return
        task = BackgroundTask(lambda _: fetch_names(base, key), self)
        self._probes[pid] = task
        def success(names):
            if self.profiles.get(pid) is profile and (base, key) == (
                    profile["base_url"].strip(), profile["api_key"].strip()):
                self._mark_reachable(pid, True, "")
        def failed(message):
            if self.profiles.get(pid) is profile and (base, key) == (
                    profile["base_url"].strip(), profile["api_key"].strip()):
                self._mark_reachable(pid, False, message)
        def finished():
            if self._probes.get(pid) is task:
                self._probes.pop(pid, None)
            task.deleteLater()
        task.succeeded.connect(success)
        task.failed.connect(failed)
        task.finished.connect(finished)
        task.start()

    def toggle_expanded(self, pid, opened):
        if opened:
            self._expanded.add(pid)
            self.check_provider(pid)
        else:
            self._expanded.discard(pid)

    def add_provider(self, pid):
        if pid == "custom" and pid in self.profiles:
            pid = "custom_" + uuid4().hex[:12]
        self._expanded.add(pid)
        if pid not in self.profiles:
            self.profiles[pid] = _profile(pid, {})
            self.changed.emit()
        self.root.setProperty("providers", self._rows())

    def remove_provider(self, pid):
        if pid in self.profiles:
            del self.profiles[pid]
            self._expanded.discard(pid)
            task = self._fetches.pop(pid, None)
            if task:
                task.cancel()
            probe = self._probes.pop(pid, None)
            if probe:
                probe.cancel()
            self._reachable.pop(pid, None)
            self.root.setProperty("providers", self._rows())
            self.changed.emit()

    def edit_provider(self, pid, field, value):
        if pid in self.profiles and field in ("name", "base_url", "api_key"):
            self.profiles[pid][field] = value
            if field in ("base_url", "api_key") and self._reachable.get(pid):
                self._mark_reachable(pid, False, t("连接信息已修改，请重新检测。"))
            self.changed.emit()

    def edit_row(self, pid, index, field, value):
        rows = self.profiles[pid]["models"]
        if not (0 <= index < len(rows)):
            return
        if field in ("id", "name"):
            rows[index][field] = value
        elif field in ("context_window", "max_output_tokens"):
            rows[index][field] = _token_count(value)
        elif field == "input_modalities":
            rows[index][field] = _input_modalities(value)
        else:
            return
        self.changed.emit()

    def rows_action(self, pid, action, index):
        data = self.profiles[pid]
        if action == "fetch":
            self.fetch_models(pid)
            return
        rows = data["models"]
        if action == "add":
            rows.append(_normalized_model(pid, {"id": "", "name": ""}))
        elif action == "remove" and 0 <= index < len(rows):
            rows.pop(index)
        elif action == "reset":
            data["models"] = [_normalized_model(pid, row) for row in _default_models(pid)]
        else:
            return
        self.root.replaceRows.emit(pid, data["models"])
        self.changed.emit()

    def fetch_models(self, pid):
        profile = self.profiles[pid]
        base, key = profile["base_url"].strip(), profile["api_key"].strip()
        if not base:
            self.root.fetchStatus.emit(pid, False, t("请先在「自定义设置」里填写 API 地址。"))
            self._mark_reachable(pid, False, t("请先填写 API 地址。"))
            return
        if pid in self._fetches:
            return
        task = BackgroundTask(lambda _: fetch_names(base, key), self)
        self._fetches[pid] = task
        self.root.fetchStatus.emit(pid, True, "")
        def success(names):
            if self.profiles.get(pid) is profile and (base, key) == (profile["base_url"].strip(), profile["api_key"].strip()):
                previous = {row.get("id"): row for row in profile["models"]}
                profile["models"] = [
                    _normalized_model(pid, dict(previous.get(n, {}), id=n,
                                                name=previous.get(n, {}).get("name") or n))
                    for n in (names or [])[:300]]
                self.root.replaceRows.emit(pid, profile["models"])
                self.changed.emit()
                self._mark_reachable(pid, True, "")
            self.root.fetchStatus.emit(pid, False, "")
        def finished():
            if self._fetches.get(pid) is task:
                self._fetches.pop(pid)
            task.deleteLater()
        task.succeeded.connect(success)
        def failed(message):
            self.root.fetchStatus.emit(pid, False, message)
            self._mark_reachable(pid, False, message)
        task.failed.connect(failed)
        task.finished.connect(finished)
        task.start()

    def download_builtin(self):
        from launcher_app.ai import model_registry
        from launcher_app.ai.assistant_defaults import LOCAL_MODEL_ID
        if self.root.property("downloading"):
            return
        self.root.setProperty("downloading", True)
        self.root.setProperty("builtinStatus", t("内置模型:下载中…"))

        def download_all(_):
            from launcher_app.ai.local_ai import ensure_runtime_installed
            ensure_runtime_installed(manual=True)
            return model_registry.download(LOCAL_MODEL_ID)

        task = BackgroundTask(download_all, self)
        task.succeeded.connect(lambda _: self.root.setProperty("builtinStatus", t("内置模型:") + t("✅ 已下载")))
        task.failed.connect(lambda message: self.root.setProperty("builtinStatus", t("内置模型:下载失败({v0})").format(v0=message)))
        task.finished.connect(lambda: self.root.setProperty("downloading", False))
        task.finished.connect(task.deleteLater)
        task.start()

    def values(self):
        settings = self._settings
        profiles = {}
        for pid, profile in self.profiles.items():
            models = []
            for row in profile["models"]:
                model_id = str(row.get("id") or "").strip()
                if not model_id:
                    continue
                modalities = row.get("input_modalities")
                if modalities is None:
                    modalities = _default_modalities(pid, model_id)
                models.append({"id": model_id, "name": str(row.get("name") or "").strip(),
                               "context_window": _token_count(row.get("context_window")),
                               "max_output_tokens": _token_count(row.get("max_output_tokens")),
                               "input_modalities": _input_modalities(modalities)})
            profiles[pid] = dict(profile, name=profile["name"].strip(), api_key=profile["api_key"].strip(),
                                 base_url=profile["base_url"].strip(), models=models)
        out = {"ai_source": settings.get("ai_source", "cloud"), "ai_strategy": settings.get("ai_strategy", "cloud_first"),
               "ai_cloud_models": {pid: data["models"] for pid, data in profiles.items()},
               "ai_cloud_api_keys": {pid: data["api_key"] for pid, data in profiles.items()},
               "ai_model_providers": profiles, "ai_local_gpu": self.root.property("gpu")}
        out["ai_local_auto_download"] = bool(self.root.property("autoDownload"))
        if out["ai_source"] == "local":
            out.update({key: settings[key] for key in ("ai_provider", "ai_model", "ai_base_url", "ai_api_key") if key in settings})
        if profiles:
            pid = settings.get("ai_cloud_provider")
            if pid not in profiles:
                pid = next(iter(profiles))
            data = profiles[pid]
            ids = [row["id"] for row in data["models"]]
            current = settings.get("ai_cloud_model")
            model = current if current in ids else next(iter(ids), "")
            out.update(ai_cloud_provider=pid, ai_cloud_base_url=data["base_url"], ai_cloud_api_key=data["api_key"], ai_cloud_model=model)
            if out["ai_source"] == "cloud":
                out.update(ai_provider=pid, ai_base_url=data["base_url"], ai_api_key=data["api_key"],
                           ai_model=model, ai_configured=bool(data["base_url"] and ids))
        return out




def __getattr__(name):
    if name != 'ModelCardsPanel':
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_window import QuickWindow

    class ModelCardsPanel(QuickWindow):
        """Standalone Qt Quick wrapper; keeps the legacy page API."""

        changed = Signal()

        def __init__(self, settings, parent=None):
            super().__init__("ModelSources.qml", model_sources_properties(settings), parent)
            self.setProperty("ai_pin_sensitive", True)
            self.root = self.rootObject()
            self._controller = ModelCardsController(settings, self.root, self)
            self._controller.changed.connect(self.changed)
            self._settings = self._controller._settings
            self._fetches = self._controller._fetches
            self._expanded = self._controller._expanded

        @property
        def profiles(self):
            return self._controller.profiles

        @profiles.setter
        def profiles(self, value):
            self._controller.profiles = value

        @staticmethod
        def _profile(pid, data):
            return _profile(pid, data)

        def _rows(self):
            return self._controller._rows()

        def values(self):
            return self._controller.values()

        def toggle_expanded(self, pid, opened):
            return self._controller.toggle_expanded(pid, opened)

        def add_provider(self, pid):
            return self._controller.add_provider(pid)

        def remove_provider(self, pid):
            return self._controller.remove_provider(pid)

        def edit_provider(self, pid, field, value):
            return self._controller.edit_provider(pid, field, value)

        def edit_row(self, pid, index, field, value):
            return self._controller.edit_row(pid, index, field, value)

        def rows_action(self, pid, action, index):
            return self._controller.rows_action(pid, action, index)

        def fetch_models(self, pid):
            return self._controller.fetch_models(pid)

        def download_builtin(self):
            return self._controller.download_builtin()
    globals()['ModelCardsPanel'] = ModelCardsPanel
    return ModelCardsPanel
