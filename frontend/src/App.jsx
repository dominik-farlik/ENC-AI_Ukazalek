import { useEffect, useState } from 'react'
import { Link, Route, Routes } from 'react-router-dom'
import Profiles from './pages/Profiles.jsx'
import Workspace from './pages/Workspace.jsx'
import ExercisePage from './pages/Exercise.jsx'

const PROVIDERS = {
  'claude-code': { label: 'Claude', note: 'přes Claude Code (předplatné)', cls: 'claude' },
  claude_code: { label: 'Claude', note: 'přes Claude Code (předplatné)', cls: 'claude' },
  anthropic: { label: 'Claude API', note: 'placené API', cls: 'claude' },
  claude: { label: 'Claude API', note: 'placené API', cls: 'claude' },
  ollama: { label: 'Ollama', note: 'lokální model', cls: 'ollama' },
  stub: { label: 'Simulace', note: 'bez LLM, odpovědi jsou jen ukázkové', cls: 'stub' },
}

/** Štítek s modelem, který právě odpovídá (podle /api/health). */
function ModelBadge() {
  const [health, setHealth] = useState(null)
  useEffect(() => {
    fetch('/api/health').then((r) => r.json()).then(setHealth).catch(() => setHealth({ error: true }))
  }, [])
  if (!health) return null
  if (health.error) return <span className="model-badge offline" title="Backend neodpovídá">⚠️ backend neběží</span>

  const p = PROVIDERS[health.llm_provider] ?? { label: health.llm_provider, note: '', cls: 'stub' }
  const model = health.llm_model ? ` · ${health.llm_model}` : ''
  return (
    <span className={`model-badge ${p.cls}`} title={`Odpovídá: ${p.label}${model} – ${p.note}`}>
      🤖 {p.label}{model}
    </span>
  )
}

export default function App() {
  return (
    <div className="app">
      <header className="topbar">
        <Link to="/" className="logo">👉 Ukazálek</Link>
        <span className="tagline">Učení po malých krocích</span>
        <ModelBadge />
      </header>
      <main className="content">
        <Routes>
          <Route path="/" element={<Profiles />} />
          <Route path="/child/:childId" element={<Workspace />} />
          <Route path="/exercise/:exerciseId" element={<ExercisePage />} />
          <Route path="*" element={<p>Stránka nenalezena. <Link to="/">Zpět</Link></p>} />
        </Routes>
      </main>
    </div>
  )
}
