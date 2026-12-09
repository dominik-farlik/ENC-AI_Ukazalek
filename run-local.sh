#!/usr/bin/env bash
# Spustí Ukazálka bez Dockeru: backend (port 8000) + frontend na http://localhost:5173
#
#   ./run-local.sh               # LLM podle backend/.env
#   ./run-local.sh claude-code   # odpovídá tvoje přihlášené Claude Code (jen osobní použití)
#   ./run-local.sh ollama        # lokální model přes Ollamu
#
# Ukončení: Ctrl+C (zastaví backend i frontend).
set -euo pipefail
cd "$(dirname "$0")"

if [ -n "${1:-}" ]; then
  export LLM_PROVIDER="$1"   # proměnná prostředí má přednost před backend/.env
fi

if [ "${LLM_PROVIDER:-}" = "claude-code" ] && ! claude auth status 2>/dev/null | grep -q '"loggedIn": true'; then
  echo "Claude Code není přihlášené. Spusť nejdřív: claude auth login" >&2
  exit 1
fi

for port in 8000 5173; do
  if lsof -nP -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; then
    echo "Port $port je obsazený – aplikace nejspíš už běží v jiném terminálu." >&2
    echo "Ukonči ji tam (Ctrl+C), nebo zjisti, co port drží: lsof -nP -iTCP:$port -sTCP:LISTEN" >&2
    exit 1
  fi
done

(cd backend && uv run uvicorn app.main:app --port 8000) &
BACKEND_PID=$!
trap 'kill $BACKEND_PID 2>/dev/null' EXIT

cd frontend
[ -d node_modules ] || npm install
npm run dev -- --strictPort
