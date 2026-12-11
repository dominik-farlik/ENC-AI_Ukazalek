# Ukazálek

[Video ukázka](https://mendelu-my.sharepoint.com/:v:/r/personal/xbudiko2_mendelu_cz/_layouts/15/stream.aspx?id=%2Fpersonal%2Fxbudiko2_mendelu_cz%2FDocuments%2FUmela_inteligence%2FUkazalek.mp4&share=cQpxWdkU4GJHRZigM1NIr7KkEgUDfiQlqTdWP5dVAmNE3NFVYg&nav=eyJyZWZlcnJhbEluZm8iOnsicmVmZXJyYWxBcHAiOiJPbmVEcml2ZUZvckJ1c2luZXNzIiwicmVmZXJyYWxBcHBQbGF0Zm9ybSI6IldlYiIsInJlZmVycmFsTW9kZSI6InZpZXciLCJyZWZlcnJhbFZpZXciOiJNeUZpbGVzTGlua0NvcHkifX0)

Prototyp AI asistenta, který dětem s vývojovou dysfázií vysvětluje školní látku po malých krocích.
Rodič nebo učitel nahraje fotky učebnice či pracovních listů a AI z nich vytvoří 10–15minutový
interaktivní tutoriál, kterým dítě samo prochází. Tutoriál končí cvičnou písemkou a kontrolními otázkami se skrytými odpověďmi.
Stack: **FastAPI + SQLite** (backend), **React + Vite** (frontend).

Projektová dokumentace (motivace, cíle a rozsah, návrh řešení, cíloví uživatelé, rizika a etika):
[`doc/dokumentace.pdf`](doc/dokumentace.pdf). Co z ní prototyp zatím neumí, shrnuje
[Stav prototypu oproti dokumentaci](#stav-prototypu-oproti-dokumentaci).

> **LLM může běžet lokálně a zdarma** přes [Ollama](https://ollama.com) (model `gemma3:12b`).
> Data dítěte ani fotky učebnic pak neopouštějí počítač. Volitelně lze přepnout na vlastní Claude Code nebo placené Claude API.
>
> Bez `backend/.env` běží backend v režimu `stub` (simulované odpovědi, žádné LLM). Pro skutečné LLM
> zkopíruj `backend/.env.example` do `backend/.env` (tam je nastavená Ollama), nebo použij `./run-local.sh <poskytovatel>`.

## Struktura repozitáře

```
backend/
  app/
    main.py, config.py, db.py, models.py, schemas.py   FastAPI aplikace, nastavení, SQLite modely
    routers/       REST API: děti, složky, cvičení (materiály, tutoriál, chat)
    llm/           klienti LLM (ollama, claude-code, anthropic, stub) a skládání kontextu
    tutorial.py    formát interaktivního tutoriálu (JSON) a jeho validace
  prompts/         výchozí prompty: plan.md (zadání učitele), chat.md (pomocník v chatu)
  tests/           testy (pytest)
frontend/
  src/pages/       Profily, pracovní plocha se složkami, stránka cvičení
  src/components/  Tutorial.jsx (přehrávač tutoriálu), Chat.jsx, Materials.jsx, FolderTree.jsx
  nginx.conf       servírování buildu a proxy /api v Dockeru
doc/dokumentace.pdf   projektová dokumentace
docker-compose.yml    spuštění přes Docker
run-local.sh          spuštění bez Dockeru (backend + frontend)
```

## Lokální LLM (Ollama) – jednorázová příprava

```bash
brew install --cask ollama-app     # nebo stáhni z https://ollama.com/download
open /Applications/Ollama.app      # Ollama pak běží v pozadí (ikona v liště)
ollama pull gemma3:12b             # ~8 GB, stačí jednou
cp backend/.env.example backend/.env   # LLM_PROVIDER=ollama už je nastavené
```

Ověření: `curl localhost:8080/api/health` (Docker) nebo `curl localhost:8000/api/health` (bez Dockeru)
vrátí `"llm_provider": "ollama"`.

| Model                  | Velikost | Kdy použít                                                       |
| ---------------------- | -------- | ---------------------------------------------------------------- |
| `gemma3:12b` (výchozí) | ~8 GB    | dobrá čeština, čte fotky učebnic; Mac s 16 GB RAM                |
| `gemma3:4b`            | ~3,3 GB  | slabší počítač (8 GB RAM) nebo rychlejší odpovědi, horší kvalita |
| `gemma3:27b`           | ~17 GB   | nejlepší kvalita, potřebuje 32 GB+ RAM                           |

Jiný model: `ollama pull <model>` a v `.env` nastav `LLM_MODEL=<model>`. Model musí umět obrázky (vision), jinak nepřečte fotky.

> Lokální modely jsou výrazně slabší než velké placené modely, zvlášť v češtině. Plán a výklad
> by měl dospělý vždy zkontrolovat (což dokument stejně požaduje).

## Spuštění s vlastním Claude

Pro ukázku na vlastním počítači může v aplikaci odpovídat tvoje přihlášené Claude Code místo lokálního modelu.
Kvalita je výrazně vyšší a platí se z tvého předplatného Claude, žádný API klíč není potřeba.
**Jen pro osobní použití:** každý spouští aplikaci na svém počítači se svým účtem. Pokud by aplikaci používali
další lidé přes jeden počítač nebo server, použij Claude API nebo Ollamu.

**Potřebuješ:**

- předplatné **Claude Pro nebo vyšší** (Claude Code na bezplatném účtu nefunguje),
- **macOS** (nebo Linux; na Windows ve WSL),
- [Homebrew](https://brew.sh) (na Macu nejjednodušší cesta k instalaci ostatního), Git, Docker není potřeba.

**1. Nainstaluj nástroje** (stačí jednou):

```bash
brew install uv node git            # Python prostředí, Node.js + npm, Git
brew install --cask claude-code     # Claude Code CLI („claude“)
```

Bez Homebrew: [uv](https://docs.astral.sh/uv/getting-started/installation/), [Node.js](https://nodejs.org) (LTS),
[Claude Code](https://code.claude.com/docs/en/setup).

**2. Přihlas se ke Claude** (otevře se prohlížeč, stačí jednou):

```bash
claude auth login
```

**3. Stáhni projekt a spusť ho:**

```bash
git clone https://github.com/dominik-farlik/ENC-AI_Ukazalek.git
cd ENC-AI_Ukazalek
./run-local.sh claude-code
```

Při prvním spuštění se automaticky nainstalují závislosti (chvíli to trvá). Pak otevři **http://localhost:5173**.
Vpravo nahoře musí být štítek **🤖 Claude**. Ukončení: Ctrl+C v terminálu.

Poznámky:

- `backend/.env` není potřeba. Pokud ho máš, `run-local.sh claude-code` přepíše jen výběr LLM a ostatní nastavení (prompty apod.) zůstanou.
- Backend musí běžet **mimo Docker**, protože v kontejneru tvoje přihlášení není. `run-local.sh` spustí backend i frontend bez Dockeru.
- Claude Code běží bez jakýchkoli nástrojů (`--tools ""`), s promptem Ukazálka a v prázdném dočasném adresáři. V aplikaci jen odpovídá textem, nespouští příkazy a nesahá na soubory.
- Data se ukládají do `backend/data/`. Docker má vlastní volume, takže cvičení z jednoho režimu v druhém neuvidíš.
- Volání z aplikace se počítají do limitů tvého předplatného. Model jde zvolit přes `CLAUDE_CODE_MODEL` v `backend/.env` (např. `sonnet`); jinak se použije výchozí model účtu.
- Pokud se aplikace ohlásí „Claude Code není přihlášené“, spusť znovu `claude auth login`.

**Claude API (volitelně, placené):** v `.env` nastav `LLM_PROVIDER=anthropic` a `ANTHROPIC_API_KEY=...`
(klíč z https://platform.claude.com). Cena je zhruba 10–25 Kč za cvičení s modelem `claude-opus-5-5`.

## Spuštění přes Docker

Potřebuješ [Docker](https://docs.docker.com/get-docker/) (na Macu Docker Desktop) s Docker Compose.
V Dockeru funguje `LLM_PROVIDER=ollama`, `anthropic` nebo `stub`; `claude-code` ne (viz výše).

```bash
cp backend/.env.example backend/.env   # pokud ještě nemáš
docker compose up -d --build
```

Aplikace poběží na **http://localhost:8080** (jiný port: `UKAZALEK_PORT=3000 docker compose up -d`).

- `frontend`: nginx servíruje sestavený React a `/api` přeposílá na backend.
- `backend`: FastAPI. Databáze a nahrané materiály jsou ve volume `ukazalek-data` a restart ani rebuild je nesmaže.
- Prompty jsou v `backend/prompts/` (připojeno do kontejneru, změna platí po `docker compose restart backend`).
- Po změně `.env` stačí `docker compose up -d`, po změně kódu `docker compose up -d --build`.
- Backend v kontejneru volá Ollamu na hostiteli přes `host.docker.internal:11434`. Ollama běží nativně, protože v Dockeru na Macu by neměla přístup ke GPU.
- Logy: `docker compose logs -f backend`. Zastavení: `docker compose down` (s `-v` smaže i data).

## Jak aplikace funguje

1. **Profil dítěte**: jméno a rok narození (volitelně poznámky). Z toho se počítá věk, který dostane LLM.
2. **Složky**: libovolně zanořené a pojmenované (např. `6. ročník / Přírodopis / Buňka`). Každé dítě má svoje.
   Cestu ke složce dostane LLM jako „zařazení látky“.
3. **Cvičení** (= jedna konverzace) prochází fázemi:
   `materiály → plán → výuka → test → hotovo`
   - **Materiály**: fotky stránek, PDF, textové soubory nebo vložený text, max. 20 MB na soubor. Ukládají se do `backend/data/uploads/`.
   - **Plán**: do LLM se pošle plánovací prompt (výchozí zadání učitele z `backend/prompts/plan.md`, lze přepsat v env) **na začátku**, za ním profil dítěte, poznámka dospělého
     a materiály (obrázky a PDF jako přílohy). LLM vrátí **interaktivní tutoriál jako JSON**
     ([`backend/app/tutorial.py`](backend/app/tutorial.py)): mise, klikací ukázky, kartičky s ukrytou odpovědí,
     cvičnou písemku a tahák. Neplatný výstup se jednou zkusí znovu.
   - **Výuka / Test**: frontend z JSON vykreslí stránku tutoriálu ([`Tutorial.jsx`](frontend/src/components/Tutorial.jsx)):
     přepínání misí, odhalování odpovědí, vyhodnocení písemky s body a opakováním. Postup dítěte se ukládá v prohlížeči.
     Záložka „💬 Zeptej se“ je chat s LLM, který zná tutoriál a odpovídá na dotazy k látce. Odpovědi v chatu jde nechat předčíst nahlas (Web Speech API).
   - U tutoriálu je pro dospělého upozornění, že obsah vytvořila AI a má ho před výukou zkontrolovat.
   - LLM píše jen data, ne HTML ani JavaScript, takže stránka vždy funguje stejně a nic od LLM se nespouští jako kód.
   - Během výuky jsou materiály zamčené. „Vytvořit tutoriál znovu“ smaže konverzaci a začne se znovu.
   - Starší cvičení bez tutoriálu se dál zobrazují jako chat.

## Kontext pro LLM

Všechny zprávy se ukládají do SQLite (tabulka `messages`), takže se kontext dá kdykoli složit znovu,
i po restartu serveru. Skládá ho [`backend/app/llm/context.py`](backend/app/llm/context.py):

```
system   = CHAT_SYSTEM_PROMPT + profil dítěte + instrukce pro aktuální fázi + pevná pravidla
messages = [ plan_request  (PLAN_PROMPT + profil + materiály + pevná pravidla + přílohy)   ← vždy
                           (při tvorbě tutoriálu navíc formát JSON z tutorial.py)
             plan          (tutoriál převedený na čitelný text)                                    ← vždy
             … posledních CONTEXT_MAX_MESSAGES zpráv konverzace ]
```

Výchozí prompty jsou v [`backend/prompts/`](backend/prompts/): `plan.md` je zadání učitele pro tvorbu
interaktivního tutoriálu (popisuje, co stránka umí: mise, kartičky, písemku, tahák), `chat.md` vede pomocníka v chatu vedle tutoriálu.

Pevná pravidla (`PLAN_RULES`, `CHAT_RULES`) přidává aplikace vždy, nezávisle na vlastních promptech:
plán začíná přepisem „Obsah materiálu“ a je pro dospělého, otázky jsou jen z látky a bez poznámek v závorkách.
Hlavně menší lokální modely bez nich odbíhaly k obecným otázkám mimo materiál.

Sousední zprávy se stejnou rolí se sloučí, protože některá API vyžadují střídání user/assistant.
Přesnou podobu kontextu ukazuje `GET /api/exercises/{id}/context`; ve frontendu ji najdeš
v panelu „Pro dospělé“ → „Kontext pro LLM“.

## LLM klienti

Všichni implementují `async def generate(self, request: LLMRequest) -> str` a vybírají se v [`llm/__init__.py`](backend/app/llm/__init__.py) podle `LLM_PROVIDER`.

**Ollama** ([`ollama_client.py`](backend/app/llm/ollama_client.py)), lokálně a zdarma:

- Fotky se zmenší na max. 1600 px a pošlou v poli `images`. PDF se vykreslí po stránkách do obrázků (max. 10 stran).
- `OLLAMA_NUM_CTX` (výchozí 16384 tokenů) nastavuje velikost kontextu. Výchozí okno Ollamy je malé a materiály by se potichu ořízly. Když kontext dojde, backend zaloguje varování.
- Model zůstává 30 minut v paměti, takže další odpovědi dítěti jsou rychlejší.

**Claude Code** ([`claude_code_client.py`](backend/app/llm/claude_code_client.py)), tvoje předplatné:

- Volá `claude -p` se `--tools ""`, `--system-prompt` (místo programátorského promptu), bez nastavení a MCP serverů.
- V režimu `-p` jdou poslat jen zprávy uživatele, proto se historie předává jako přepis rozhovoru. Fotky jdou jako `image` bloky, PDF jako `document` bloky.
- Důkladnost přemýšlení nastavují `LLM_EFFORT_PLAN` a `LLM_EFFORT_CHAT` (předává se jako `--effort`).

**Claude API** ([`anthropic_client.py`](backend/app/llm/anthropic_client.py)), placené:

- Fotky jdou jako `image` bloky, PDF jako `document` bloky. Materiály se čtou z prompt cache.
- Nastavení: `LLM_EFFORT_PLAN` a `LLM_EFFORT_CHAT`. `LLM_FALLBACKS` zapíná záložní model, když Claude žádost odmítne.

## Konfigurace (`backend/.env`)

| Proměnná                                                      | Význam                                                                                                                                        |
| ------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------- |
| `PLAN_PROMPT` / `PLAN_PROMPT_FILE`                            | Přepíše plánovací prompt (výchozí `backend/prompts/plan.md`; soubor má přednost)                                                              |
| `CHAT_SYSTEM_PROMPT` / `CHAT_SYSTEM_PROMPT_FILE`              | Přepíše systémový prompt konverzace (výchozí `backend/prompts/chat.md`)                                                                       |
| `CONTEXT_MAX_MESSAGES`                                        | Kolik posledních zpráv konverzace posílat (0 = všechny)                                                                                       |
| `LLM_PROVIDER`                                                | `ollama` (lokálně, zdarma), `claude-code` (předplatné, osobně), `anthropic` (Claude API) nebo `stub` (simulace; výchozí, když není nastaveno) |
| `LLM_MODEL`                                                   | Model; prázdné = `gemma3:12b` (Ollama) / `claude-opus-5-5` (Claude)                                                                           |
| `OLLAMA_BASE_URL`, `OLLAMA_NUM_CTX`, `OLLAMA_TIMEOUT`         | Adresa Ollamy, velikost kontextu a časový limit volání (výchozí 600 s)                                                                        |
| `CLAUDE_CODE_MODEL`, `CLAUDE_CODE_BIN`, `CLAUDE_CODE_TIMEOUT` | Model, cesta k CLI a časový limit (výchozí 600 s) pro režim `claude-code`                                                                     |
| `ANTHROPIC_API_KEY` (nebo `LLM_API_KEY`)                      | API klíč pro Claude                                                                                                                           |
| `LLM_EFFORT_PLAN`, `LLM_EFFORT_CHAT`                          | Důkladnost přemýšlení (`anthropic` i `claude-code`): `low` … `max`                                                                            |
| `LLM_FALLBACKS`                                               | Záložní model při odmítnutí (výchozí `true`)                                                                                                  |
| `DATABASE_URL`, `UPLOAD_DIR`, `CORS_ORIGINS`                  | Úložiště a CORS                                                                                                                               |
