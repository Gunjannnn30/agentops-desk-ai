from __future__ import annotations

from app.config import get_settings
from app.providers.base import AIProvider
from app.providers.demo import DemoAIProvider
from app.providers.gemini_provider import GeminiProvider
from app.providers.openai_provider import OpenAIProvider


def get_ai_provider(override: str | None = None) -> AIProvider:
    settings = get_settings()
    selected = (override or settings.ai_provider).lower()
    if selected == "openai" and settings.openai_api_key:
        return OpenAIProvider()
    if selected == "gemini" and settings.gemini_api_key:
        return GeminiProvider()
    return DemoAIProvider()
