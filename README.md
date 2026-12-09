# Ukazálek

Prototyp AI asistenta, který dětem s vývojovou dysfázií vysvětluje školní látku po malých krocích.
Stack: **FastAPI + SQLite** (backend), **React + Vite** (frontend).

> Napojení na LLM zatím není hotové. Za rozhraním `LLMClient` běží atrapa (`StubLLMClient`),
> která vrací simulované odpovědi. Ukládání a skládání kontextu je hotové.

## Spuštění přes Docker (doporučeno)

```bash
cp backend/.env.example backend/.env   # nepovinné – prompty, LLM klíč…
docker compose up -d --build
```

Aplikace poběží na **http://localhost:8080** (jiný port: `UKAZALEK_PORT=3000 docker compose up -d`).

- `frontend`: nginx servíruje sestavený React a `/api` přeposílá na backend.
- `backend`: FastAPI. Databáze a nahrané materiály jsou ve volume `ukazalek-data` a restart ani rebuild je nesmaže.
- Delší prompty dej do `backend/prompts/` (připojeno do kontejneru) a v `.env` nastav např. `PLAN_PROMPT_FILE=/app/prompts/plan.md`.
- Po změně `.env` stačí `docker compose up -d`, po změně kódu `docker compose up -d --build`.
- Logy: `docker compose logs -f backend`. Zastavení: `docker compose down` (s `-v` smaže i data).

## Spuštění pro vývoj (bez Dockeru)

```bash
# backend (http://localhost:8000, dokumentace API na /docs)
cd backend
cp .env.example .env        # uprav prompty apod.
uv sync
uv run uvicorn app.main:app --reload --port 8000

# frontend (http://localhost:5173, /api přeposílá na backend)
cd frontend
npm install
npm run dev
```

Testy backendu: `cd backend && uv run pytest`

## Jak aplikace funguje

1. **Profil dítěte**: jméno a rok narození (volitelně poznámky). Z toho se počítá věk, který dostane LLM.
2. **Složky**: libovolně zanořené a pojmenované (např. `6. ročník / Přírodopis / Buňka`). Každé dítě má svoje.
   Cestu ke složce dostane LLM jako „zařazení látky“.
3. **Cvičení** (= jedna konverzace) prochází fázemi:
   `materiály → plán → výuka → test → hotovo`
   - **Materiály**: fotky stránek, PDF, textové soubory nebo vložený text. Ukládají se do `backend/data/uploads/`.
   - **Plán**: do LLM se pošle `PLAN_PROMPT` (z env) **na začátku**, za ním profil dítěte, poznámka dospělého
     a materiály (obrázky a PDF jako přílohy). Odpověď se uloží jako plán výuky.
   - **Výuka / Test**: konverzace dítěte s LLM. Při přepnutí fáze dostane LLM skrytou instrukci a novou fázi zahájí sám.
   - Během výuky jsou materiály zamčené. „Vytvořit plán znovu“ smaže konverzaci a začne se znovu.

## Kontext pro LLM

Všechny zprávy se ukládají do SQLite (tabulka `messages`), takže se kontext dá kdykoli složit znovu,
i po restartu serveru. Skládá ho [`backend/app/llm/context.py`](backend/app/llm/context.py):

```
system   = CHAT_SYSTEM_PROMPT + profil dítěte + instrukce pro aktuální fázi
messages = [ plan_request  (PLAN_PROMPT + profil + materiály + přílohy)   ← vždy
             plan          (odpověď LLM)                                    ← vždy
             … posledních CONTEXT_MAX_MESSAGES zpráv konverzace ]
```

Sousední zprávy se stejnou rolí se sloučí, protože některá API vyžadují střídání user/assistant.
Přesnou podobu kontextu ukazuje `GET /api/exercises/{id}/context`; ve frontendu ji najdeš
v panelu „Pro dospělé“ → „Kontext pro LLM“.

## Napojení skutečného LLM

1. Vytvoř třídu s metodou `async def generate(self, request: LLMRequest) -> str` (vzor: [`llm/stub.py`](backend/app/llm/stub.py)).
   `request.system`, `request.messages[*].parts` obsahují `TextPart` a `FilePart` (cesta k souboru + MIME typ),
   klient si je převede do formátu API (např. obrázky do base64).
2. Zaregistruj ji v `get_llm_client()` v [`llm/__init__.py`](backend/app/llm/__init__.py) a nastav `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY` v `.env`.

## Konfigurace (`backend/.env`)

| Proměnná | Význam |
|---|---|
| `PLAN_PROMPT` / `PLAN_PROMPT_FILE` | Vlastní prompt na začátku volání pro plán (soubor má přednost) |
| `CHAT_SYSTEM_PROMPT` / `CHAT_SYSTEM_PROMPT_FILE` | Systémový prompt konverzace |
| `CONTEXT_MAX_MESSAGES` | Kolik posledních zpráv konverzace posílat (0 = všechny) |
| `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY` | Volba LLM (zatím jen `stub`) |
| `DATABASE_URL`, `UPLOAD_DIR`, `CORS_ORIGINS` | Úložiště a CORS |
