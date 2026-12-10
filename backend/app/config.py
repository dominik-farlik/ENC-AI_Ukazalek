from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent

PROMPTS_DIR = BACKEND_DIR / "prompts"


def _default_prompt(name: str, fallback: str) -> str:
    """Výchozí prompt z backend/prompts/<name> (je v repozitáři); záloha, kdyby soubor chyběl."""
    path = PROMPTS_DIR / name
    return path.read_text(encoding="utf-8").strip() if path.is_file() else fallback


# Výchozí plánovací prompt = zadání učitele (prompts/plan.md). PLAN_PROMPT / PLAN_PROMPT_FILE ho přepíšou.
DEFAULT_PLAN_PROMPT = _default_prompt(
    "plan.md",
    "Jsi Ukazálek, trpělivý asistent pro děti s vývojovou dysfázií. "
    "Z přiložených materiálů vytvoř plán 10–15minutového tutoriálu: motivace, "
    "výklad 3–5 klíčových pojmů, procvičení, shrnutí, test a kontrolní otázky. "
    "Používej krátké a jednoduché věty. Vycházej pouze z materiálů.",
)

DEFAULT_CHAT_SYSTEM_PROMPT = _default_prompt(
    "chat.md",
    "Jsi Ukazálek. Vedeš dítě podle plánu po malých krocích. Jeden pojem najednou, "
    "krátké věty, vlídná a povzbudivá zpětná vazba. Dítě nehodnoť ani nesrovnávej. "
    "Vycházej jen z nahraných materiálů.",
)


# Krátké prompty z dřívějšího .env.example. Kdo si .env zkopíroval dřív, má je tam pořád –
# berou se jako nenastavené, aby platilo zadání učitele z prompts/.
_OLD_EXAMPLE_PROMPTS = {
    "Jsi Ukazálek, trpělivý asistent pro děti s vývojovou dysfázií. Z přiložených materiálů vytvoř plán "
    "10–15minutového tutoriálu: motivace, výklad 3–5 klíčových pojmů, procvičení, shrnutí, test a kontrolní "
    "otázky. Používej krátké a jednoduché věty. Vycházej pouze z materiálů.",
    "Jsi Ukazálek. Vedeš dítě podle plánu po malých krocích. Jeden pojem najednou, krátké věty, vlídná a "
    "povzbudivá zpětná vazba. Dítě nehodnoť ani nesrovnávej. Vycházej jen z nahraných materiálů.",
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    database_url: str = "sqlite:///./data/ukazalek.db"
    upload_dir: str = "./data/uploads"
    cors_origins: str = "http://localhost:5173"

    # "stub" | "ollama" (lokálně, zdarma) | "claude-code" (tvoje předplatné, jen osobně) | "anthropic" (API)
    llm_provider: str = "stub"
    llm_model: str = ""  # prázdné = výchozí model poskytovatele (gemma3:12b / claude-opus-5-5)
    llm_api_key: str = ""  # alternativa k ANTHROPIC_API_KEY
    anthropic_api_key: str = ""  # načte se i z backend/.env (SDK samo čte jen os.environ)
    llm_effort_plan: str = "high"  # low | medium | high | xhigh | max
    llm_effort_chat: str = "medium"
    llm_fallbacks: bool = True  # server-side fallback při odmítnutí (refusal)

    # Ollama (lokální modely)
    ollama_base_url: str = "http://localhost:11434"
    ollama_num_ctx: int = 16384  # velikost kontextového okna v tokenech
    ollama_timeout: float = 600.0  # sekundy

    # Claude Code CLI (jen při spuštění backendu mimo Docker)
    claude_code_bin: str = "claude"
    claude_code_model: str = ""  # prázdné = výchozí model účtu; LLM_MODEL se zde nepoužívá
    claude_code_timeout: float = 600.0

    plan_prompt: str = DEFAULT_PLAN_PROMPT
    plan_prompt_file: str | None = None
    chat_system_prompt: str = DEFAULT_CHAT_SYSTEM_PROMPT
    chat_system_prompt_file: str | None = None

    context_max_messages: int = 40

    @staticmethod
    def _resolve(path: str) -> Path:
        p = Path(path)
        return p if p.is_absolute() else (BACKEND_DIR / p).resolve()

    @staticmethod
    def _prompt(inline: str, file: str | None) -> str:
        if file:
            return Settings._resolve(file).read_text(encoding="utf-8").strip()
        return inline.strip()

    def get_plan_prompt(self) -> str:
        inline = DEFAULT_PLAN_PROMPT if self.plan_prompt.strip() in _OLD_EXAMPLE_PROMPTS else self.plan_prompt
        return self._prompt(inline, self.plan_prompt_file)

    def get_chat_system_prompt(self) -> str:
        inline = self.chat_system_prompt
        if inline.strip() in _OLD_EXAMPLE_PROMPTS:
            inline = DEFAULT_CHAT_SYSTEM_PROMPT
        return self._prompt(inline, self.chat_system_prompt_file)

    @property
    def upload_path(self) -> Path:
        return self._resolve(self.upload_dir)

    @property
    def resolved_database_url(self) -> str:
        prefix = "sqlite:///"
        if self.database_url.startswith(prefix) and not self.database_url.startswith(prefix + "/"):
            return prefix + str(self._resolve(self.database_url[len(prefix):]))
        return self.database_url

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
