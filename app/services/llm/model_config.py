"""Explicit task model selection; never reuse a previous provider's defaults."""
from app.config import settings


def resolve_models(config: dict | None = None) -> dict:
    config = config or {}
    # Existing QuickML/Gemini activeModel documents cannot choose a model on
    # OpenRouter accidentally. New admin writes explicitly identify the provider.
    selected = config if config.get('provider') == 'openrouter' else {}
    return {
        'provider': 'openrouter',
        'activeModel': selected.get('activeModel') or settings.OPENROUTER_TEXT_MODEL,
        'activeReceiptModel': selected.get('activeReceiptModel') or settings.OPENROUTER_RECEIPT_MODEL,
    }
