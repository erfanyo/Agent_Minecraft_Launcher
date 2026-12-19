from launcher_app.ai.reasoning import apply_reasoning, model_key


def request(host, model, effort, levels=(), recovering=False):
    settings = {'ai_provider': 'test', 'ai_model': model, 'ai_base_url': 'https://' + host + '/v1'}
    key = model_key(settings)
    settings.update(ai_model_efforts={key: effort}, ai_custom_effort_levels={key: list(levels)})
    body = {'max_tokens': 256}
    apply_reasoning(body, settings, recovering=recovering)
    return body


def test_protocol_specific_controls():
    assert request('api.deepseek.com', 'deepseek-flash', 'max')['reasoning_effort'] == 'max'
    assert request('api.deepseek.com', 'deepseek-flash', 'max', recovering=True) == {
        'max_tokens': 256, 'thinking': {'type': 'disabled'}}
    assert request('api.siliconflow.cn', 'deepseek-ai/DeepSeek-V4-Flash', 'max') == {
        'max_tokens': 256, 'reasoning_effort': 'max'}
    assert request('dashscope.aliyuncs.com', 'qwen-plus', 'on')['enable_thinking'] is True
    assert request('api.openai.com', 'o3', 'high') == {'max_completion_tokens': 256, 'reasoning_effort': 'high'}


def test_custom_model_does_not_inherit_another_endpoints_preset():
    assert request('localhost', 'deepseek-flash', 'high', recovering=True) == {'max_tokens': 256}
    assert request('localhost', 'deepseek-flash', 'strong', ['strong'])['reasoning_effort'] == 'strong'
    assert request('localhost', 'custom', 'high', ['low']) == {'max_tokens': 256}
