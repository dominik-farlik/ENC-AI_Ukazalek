from functools import lru_cache

from ..config import get_settings
from .base import FilePart, LLMClient, LLMMessage, LLMRequest, TextPart
from .stub import StubLLMClient

__all__ = ["FilePart", "LLMClient", "LLMMessage", "LLMRequest", "TextPart", "get_llm_client"]


@lru_cache
def get_llm_client() -> LLMClient:
    """Vrátí klienta podle LLM_PROVIDER (sdílený, aby se znovu používalo HTTP spojení)."""
    settings = get_settings()
    provider = settings.llm_provider.lower()
    if provider == "stub":
        return StubLLMClient()
    if provider == "ollama":
        from .ollama_client import OllamaLLMClient

        return OllamaLLMClient(settings)
    if provider in ("claude-code", "claude_code"):
        from .claude_code_client import ClaudeCodeLLMClient

        return ClaudeCodeLLMClient(settings)
    if provider in ("anthropic", "claude"):
        from .anthropic_client import AnthropicLLMClient

        return AnthropicLLMClient(settings)
    raise RuntimeError(f"Neznámý LLM_PROVIDER: {provider!r} (podporováno: 'stub', 'ollama', 'claude-code', 'anthropic')")
