import json
from unittest.mock import AsyncMock

import httpx
import pytest

from app.config import settings
from app.services.llm.openrouter_provider import OpenRouterLLMProvider
from app.services.llm.model_config import resolve_models
from app.services import llm_service


def transport(monkeypatch, handler):
    client_class = httpx.AsyncClient
    monkeypatch.setattr(httpx, 'AsyncClient', lambda **kw: client_class(
        transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(settings, 'OPENROUTER_API_KEY', 'private-test-key')


@pytest.mark.asyncio
async def test_text_request_uses_bearer_key_and_exact_model(monkeypatch):
    def handler(request):
        assert str(request.url) == 'https://openrouter.ai/api/v1/chat/completions'
        assert request.headers['Authorization'] == 'Bearer private-test-key'
        body = json.loads(request.content)
        assert body['model'] == 'chosen/text-model'
        assert body['messages'] == [{'role': 'user', 'content': 'lunch 20'}]
        return httpx.Response(200, json={
            'choices': [{'message': {'content': '{"amount":20}'}}],
            'usage': {'prompt_tokens': 3, 'completion_tokens': 2},
        })
    transport(monkeypatch, handler)
    text, usage = await OpenRouterLLMProvider().generate_content('chosen/text-model', 'lunch 20')
    assert text == '{"amount":20}'
    assert usage['total_tokens'] == 5


@pytest.mark.asyncio
async def test_receipt_uses_independent_model_and_private_image(monkeypatch):
    def handler(request):
        body = json.loads(request.content)
        assert body['model'] == 'chosen/image-model'
        assert body['messages'][0]['content'] == [
            {'type': 'text', 'text': 'read receipt'},
            {'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,QUJD'}},
        ]
        return httpx.Response(200, json={'choices': [{'message': {'content': '{}'}}]})
    transport(monkeypatch, handler)
    text, usage = await OpenRouterLLMProvider().generate_vision_content(
        'chosen/image-model', 'read receipt', 'QUJD', 'image/png')
    assert text == '{}'
    assert usage['total_tokens'] == 0


@pytest.mark.asyncio
async def test_missing_key_or_model_never_makes_a_request(monkeypatch):
    monkeypatch.setattr(settings, 'OPENROUTER_API_KEY', '')
    with pytest.raises(RuntimeError, match='OPENROUTER_API_KEY'):
        await OpenRouterLLMProvider().generate_content('chosen/model', 'test')
    monkeypatch.setattr(settings, 'OPENROUTER_API_KEY', 'private-test-key')
    with pytest.raises(RuntimeError, match='Choose an OpenRouter model'):
        await OpenRouterLLMProvider().generate_content('', 'test')


@pytest.mark.parametrize('response', [
    httpx.Response(401, text='private-test-key sensitive-image'),
    httpx.Response(429, text='private-test-key sensitive-image'),
    httpx.Response(200, text='not json private-test-key'),
    httpx.Response(200, json={'error': {'message': 'private-test-key'}}),
    httpx.Response(200, json={'choices': [{'message': {'content': None}}]}),
])
@pytest.mark.asyncio
async def test_provider_failures_are_safe_and_not_retried(monkeypatch, response):
    calls = []
    def handler(request):
        calls.append(request)
        return response
    transport(monkeypatch, handler)
    with pytest.raises(RuntimeError) as error:
        await OpenRouterLLMProvider().generate_content('chosen/model', 'sensitive-image')
    assert 'private-test-key' not in str(error.value)
    assert 'sensitive-image' not in str(error.value)
    assert len(calls) == 1


@pytest.mark.asyncio
async def test_timeout_does_not_expose_request(monkeypatch):
    def handler(request):
        raise httpx.ReadTimeout('private-test-key', request=request)
    transport(monkeypatch, handler)
    with pytest.raises(RuntimeError, match='timed out') as error:
        await OpenRouterLLMProvider().generate_content('chosen/model', 'secret prompt')
    assert 'private-test-key' not in str(error.value)


def test_models_are_explicit_and_stale_provider_settings_are_ignored(monkeypatch):
    monkeypatch.setattr(settings, 'OPENROUTER_TEXT_MODEL', '')
    monkeypatch.setattr(settings, 'OPENROUTER_RECEIPT_MODEL', '')
    assert resolve_models({'activeModel': 'old-provider-model'})['activeModel'] == ''
    monkeypatch.setattr(settings, 'OPENROUTER_TEXT_MODEL', 'chosen/text')
    monkeypatch.setattr(settings, 'OPENROUTER_RECEIPT_MODEL', 'chosen/receipt')
    result = resolve_models({'provider': 'openrouter', 'activeModel': 'override/text'})
    assert result['activeModel'] == 'override/text'
    assert result['activeReceiptModel'] == 'chosen/receipt'


def test_cleaning_json_preserves_expense_names():
    value = '{"name":"JSON store `purchase`"}'
    assert llm_service._clean_json_response(f'```json\n{value}\n```') == value
    assert llm_service._clean_json_response(value) == value


@pytest.mark.asyncio
async def test_service_routes_text_and_receipt_to_separate_configured_models(monkeypatch):
    db = AsyncMock()
    db.prompts.find_one.return_value = {'_id': 'prompt', 'prompt': 'Parse: '}
    db.settings.find_one.return_value = {
        'provider': 'openrouter', 'activeModel': 'chosen/text',
        'activeReceiptModel': 'chosen/receipt',
    }
    provider = AsyncMock()
    result = ('{"amount":1}', {'prompt_tokens': 1, 'completion_tokens': 1, 'total_tokens': 2})
    provider.generate_content.return_value = result
    provider.generate_vision_content.return_value = result
    monkeypatch.setattr(llm_service, 'OpenRouterLLMProvider', lambda: provider)
    from app.services import site_settings
    monkeypatch.setattr(site_settings, 'get_site_settings', AsyncMock(return_value={'llmEnabled': True}))
    await llm_service.generate_text_content(db, 'chat', 'lunch')
    await llm_service.process_expense_from_receipt(db, 'QUJD', 'image/png')
    provider.generate_content.assert_awaited_once_with('chosen/text', 'Parse: lunch')
    provider.generate_vision_content.assert_awaited_once_with('chosen/receipt', 'Parse: ', 'QUJD', 'image/png')
