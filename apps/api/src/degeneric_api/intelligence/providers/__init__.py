"""Provider registry.

The provider is chosen from configuration. An unknown name never stops the
pipeline: the rules build every recommendation and the report says no model
was used.
"""

from __future__ import annotations

import logging

from degeneric_api.config import Settings
from degeneric_api.intelligence.providers.base import (
    ProviderError,
    ProviderResponse,
    ReasoningProvider,
    ReasoningRequest,
)
from degeneric_api.intelligence.providers.openai_compatible import (
    OpenAICompatibleProvider,
)

logger = logging.getLogger(__name__)

OPENAI_COMPATIBLE_NAMES = {
    "openai",
    "openai_compatible",
    "openai-compatible",
    "byteplus",
    "custom",
}

__all__ = [
    "OPENAI_COMPATIBLE_NAMES",
    "OpenAICompatibleProvider",
    "ProviderError",
    "ProviderResponse",
    "ReasoningProvider",
    "ReasoningRequest",
    "get_provider",
]


def get_provider(settings: Settings) -> ReasoningProvider | None:
    """Build the configured provider, or return ``None`` for rules only."""
    name = (settings.ai_provider or "").strip().lower()
    if name in {"", "none", "off", "rules"}:
        return None
    if name in OPENAI_COMPATIBLE_NAMES:
        provider = OpenAICompatibleProvider(
            api_key=settings.ai_api_key,
            model=settings.ai_model,
            base_url=settings.ai_base_url,
            timeout_seconds=settings.ai_timeout_seconds,
            max_retries=settings.ai_max_retries,
            input_cost_per_million=settings.ai_input_cost_per_million,
            output_cost_per_million=settings.ai_output_cost_per_million,
        )
        if not provider.available:
            logger.info(
                "intelligence_provider_incomplete", extra={"extra_fields": {"provider": name}}
            )
            return None
        return provider
    logger.warning("intelligence_provider_unknown", extra={"extra_fields": {"provider": name}})
    return None
