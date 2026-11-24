from ..config import get_settings
from .base import FilePart, LLMClient, LLMMessage, LLMRequest, TextPart
from .stub import StubLLMClient

__all__ = ["FilePart", "LLMClient", "LLMMessage", "LLMRequest", "TextPart", "get_llm_client"]


def get_llm_client() -> LLMClient:
    """Vrátí klienta podle LLM_PROVIDER. Nové poskytovatele přidej sem."""
    provider = get_settings().llm_provider.lower()
    if provider == "stub":
        return StubLLMClient()
    raise RuntimeError(f"Neznámý LLM_PROVIDER: {provider!r} (zatím je implementován jen 'stub')")
