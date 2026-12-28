"""OpenRouter chat completions for expense text and receipt image inputs."""
import httpx

from app.config import settings
from .provider_base import BaseLLMProvider


class OpenRouterLLMProvider(BaseLLMProvider):
    async def _request(self, payload: dict) -> dict:
        if not settings.OPENROUTER_API_KEY.strip():
            raise RuntimeError('OPENROUTER_API_KEY is not configured')
        if not payload.get('model', '').strip():
            raise RuntimeError('Choose an OpenRouter model for this task before enabling it')
        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(
                    'https://openrouter.ai/api/v1/chat/completions',
                    headers={'Authorization': f'Bearer {settings.OPENROUTER_API_KEY}'},
                    json=payload,
                )
        except httpx.HTTPError:
            raise RuntimeError('OpenRouter request failed or timed out') from None
        if response.status_code != 200:
            # Never expose provider bodies, prompts, images or credentials.
            raise RuntimeError(f'OpenRouter request failed: HTTP {response.status_code}')
        try:
            data = response.json()
        except ValueError:
            raise RuntimeError('OpenRouter returned a non-JSON response') from None
        if not isinstance(data, dict) or data.get('error'):
            raise RuntimeError('OpenRouter could not complete the request')
        return data

    async def _generate(self, model: str, content):
        data = await self._request({
            'model': model,
            'messages': [{'role': 'user', 'content': content}],
            'temperature': 0.1,
            'stream': False,
        })
        choices = data.get('choices') or []
        message = choices[0].get('message', {}) if choices else {}
        text = message.get('content')
        if isinstance(text, list):
            text = ''.join(part.get('text', '') for part in text
                           if isinstance(part, dict) and part.get('type') == 'text')
        if not isinstance(text, str) or not text.strip():
            raise RuntimeError('OpenRouter returned no usable completion text')
        usage = data.get('usage') or {}
        prompt_tokens = int(usage.get('prompt_tokens') or 0)
        completion_tokens = int(usage.get('completion_tokens') or 0)
        return text, {
            'prompt_tokens': prompt_tokens,
            'completion_tokens': completion_tokens,
            'total_tokens': int(usage.get('total_tokens') or prompt_tokens + completion_tokens),
        }

    async def generate_content(self, model_name: str, prompt: str):
        return await self._generate(model_name, prompt)

    async def generate_vision_content(self, model_name: str, prompt: str,
                                      image_base64: str, mime_type: str):
        if mime_type not in {'image/jpeg', 'image/png', 'image/webp', 'image/gif'}:
            raise RuntimeError('Unsupported receipt image type')
        return await self._generate(model_name, [
            {'type': 'text', 'text': prompt},
            {'type': 'image_url', 'image_url': {
                'url': f'data:{mime_type};base64,{image_base64}',
            }},
        ])
