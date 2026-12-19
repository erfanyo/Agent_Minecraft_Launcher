"""Shared API model catalog and explicit selection, independent of Qt."""


def active_model_record(settings):
    """Return the configured row for the currently active API model, if any."""
    pid = str(settings.get('ai_provider') or settings.get('ai_cloud_provider') or '')
    mid = str(settings.get('ai_model') or settings.get('ai_cloud_model') or '')
    profiles = settings.get('ai_model_providers') or {}
    rows = (profiles.get(pid) or {}).get('models')
    if not rows:
        rows = (settings.get('ai_cloud_models') or {}).get(pid) or []
    for row in rows:
        if isinstance(row, dict) and str(row.get('id') or '').strip() == mid:
            return row
    return {}


def _positive_int(value):
    try:
        number = int(value)
    except (TypeError, ValueError):
        return 0
    return max(0, number)


def model_context_window(settings, default=65536):
    """Context budget owned by the active model card only.

    The old global ``context_window`` preference is intentionally ignored now;
    switching models must switch the context budget without another setting.
    """
    value = _positive_int(active_model_record(settings).get('context_window'))
    return value or default


def model_max_output_tokens(settings, default=4096):
    """Per-model output limit, falling back to the caller's default."""
    return _positive_int(active_model_record(settings).get('max_output_tokens')) or default


def model_input_modalities(settings):
    """Explicit per-model modalities, or None when the model has no override."""
    value = active_model_record(settings).get('input_modalities')
    if not isinstance(value, (list, tuple)):
        return None
    return [name for name in ('text', 'image') if name in value]


def api_models(settings):
    items = []
    profiles = settings.get('ai_model_providers') or {}
    for pid, profile in profiles.items():
        label = profile.get('name') or ('自定义' if pid.startswith('custom') else pid)
        for model in profile.get('models') or []:
            mid = str(model.get('id') or '').strip()
            if mid:
                items.append((f'cloud:{pid}:{mid}', f"{label} · {model.get('name') or mid}"))
    pid = settings.get('ai_cloud_provider') or 'cloud'
    mid = settings.get('ai_cloud_model') or ''
    key = f'cloud:{pid}:{mid}'
    if mid and not any(i[0] == key for i in items):
        items.append((key, f'{pid} · {mid}'))
    return items


def activate_api(settings, pid, model):
    profile = (settings.get('ai_model_providers') or {}).get(pid)
    if profile is not None:
        base, key = profile.get('base_url', ''), profile.get('api_key', '')
    elif pid == settings.get('ai_cloud_provider'):
        base, key = settings.get('ai_cloud_base_url', ''), settings.get('ai_cloud_api_key', '')
    else:
        raise ValueError('模型来源已删除，请重新选择。')
    settings.update(ai_source='cloud', ai_strategy='cloud_first',
                    ai_cloud_provider=pid, ai_cloud_model=model,
                    ai_cloud_base_url=base, ai_cloud_api_key=key,
                    ai_provider=pid, ai_model=model, ai_base_url=base, ai_api_key=key,
                    ai_configured=bool(base and model))
