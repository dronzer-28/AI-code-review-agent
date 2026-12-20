"""Factory for creating LLM providers per specialist."""
from __future__ import annotations

from ..config import Config
from .base import LLMProvider


def create_provider_for_specialist(specialist: str, config: Config) -> LLMProvider:
    """Create an LLM provider configured for a specific specialist agent."""
    if config.llm_provider == "anthropic":
        from .anthropic import AnthropicProvider

        if not config.anthropic_api_key:
            raise ValueError("ANTHROPIC_API_KEY required for anthropic provider")
        model = config.specialist_models.get(specialist, config.anthropic_model)
        return AnthropicProvider(api_key=config.anthropic_api_key, model=model)

    if config.llm_provider == "groq":
        from .groq import GroqProvider

        if not config.groq_api_key:
            raise ValueError("GROQ_API_KEY required for groq provider")
        model = config.specialist_models.get(specialist, config.groq_model)
        return GroqProvider(api_key=config.groq_api_key, model=model)

    from .ollama import OllamaProvider

    return OllamaProvider(model=config.ollama_model, host=config.ollama_host)
