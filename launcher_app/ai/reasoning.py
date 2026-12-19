"""Reasoning controls for the selected Chat Completions endpoint and model."""
import re
from urllib.parse import urlsplit


def model_key(settings):
    return f"{settings.get('ai_provider', '')}:{settings.get('ai_model', '')}"


def capability(settings):
    host = urlsplit(settings.get('ai_base_url') or '').hostname
    model = settings.get('ai_model', '')
    if host == 'api.deepseek.com' and model in ('deepseek-flash', 'deepseek-v4-flash', 'deepseek-v4-pro'):
        return 'deepseek', ('none', 'low', 'high', 'max')
    if host in ('dashscope.aliyuncs.com', 'dashscope-intl.aliyuncs.com') and model in (
            'qwen-plus', 'qwen4-max'):
        return 'enable_thinking', ('none', 'on')
    if host in ('api.siliconflow.cn', 'api.siliconflow.com'):
        if model == 'deepseek-ai/DeepSeek-V4-Flash':
            return 'reasoning_effort', ('high', 'max')
        if model == 'Qwen/Qwen3-8B':
            return 'enable_thinking', ('none', 'on')
    if host == 'api.openai.com' and model in ('o3', 'o3-mini', 'o4-mini'):
        return 'openai', ('low', 'medium', 'high')
    custom = (settings.get('ai_custom_effort_levels') or {}).get(model_key(settings), [])
    return 'custom', tuple(level for level in custom if valid_level(level)) if isinstance(custom, list) else ()


def valid_level(level):
    return isinstance(level, str) and level != 'auto' and bool(re.fullmatch(r'[a-z0-9_-]{1,32}', level))


def selected(settings):
    value = (settings.get('ai_model_efforts') or {}).get(model_key(settings))
    return value if value in capability(settings)[1] else 'auto'


def apply_reasoning(body, settings, recovering=False):
    kind, levels = capability(settings)
    if kind == 'openai':
        body['max_completion_tokens'] = body.pop('max_tokens')
    effort = selected(settings)
    if recovering and 'none' in levels and kind in ('deepseek', 'enable_thinking'):
        effort = 'none'
    if effort == 'auto':
        return
    if kind == 'deepseek':
        body['thinking'] = {'type': 'disabled' if effort == 'none' else 'enabled'}
        if effort != 'none':
            body['reasoning_effort'] = effort
    elif kind == 'enable_thinking':
        body['enable_thinking'] = effort == 'on'
    else:
        body['reasoning_effort'] = effort
