import { useEffect, useMemo, useState } from 'react'
import Markdown from 'react-markdown'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, buildTree, PHASES } from '../api.js'
import Chat from '../components/Chat.jsx'
import InlineInput from '../components/InlineInput.jsx'
import Materials from '../components/Materials.jsx'
import Tutorial from '../components/Tutorial.jsx'

const NEXT_PHASE = {
  plan: { phase: 'learning', label: '💡 Začít výuku' },
  learning: { phase: 'test', label: '🧪 Přejít na test' },
  test: { phase: 'done', label: '⭐ Dokončit' },
}

export default function ExercisePage() {
  const { exerciseId } = useParams()
  const navigate = useNavigate()
  const [ex, setEx] = useState(null)
  const [child, setChild] = useState(null)
  const [folders, setFolders] = useState([])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState('')
  const [renaming, setRenaming] = useState(false)
  const [note, setNote] = useState('')
  const [showAdult, setShowAdult] = useState(false)
  const [context, setContext] = useState(null)

  const load = async () => {
    try {
      const e = await api.getExercise(exerciseId)
      setEx(e); setNote(e.parent_note)
      if (!child || child.id !== e.child_id) {
        const [c, f] = await Promise.all([api.getChild(e.child_id), api.listFolders(e.child_id)])
        setChild(c); setFolders(f)
      }
    } catch (err) { setError(err.message) }
  }
  useEffect(() => { load() }, [exerciseId])

  const folderOptions = useMemo(() => {
    const out = []
    const walk = (nodes, prefix) => nodes.forEach((n) => {
      out.push({ id: n.id, label: prefix + n.name })
      walk(n.children, prefix + n.name + ' / ')
    })
    walk(buildTree(folders).roots, '')
    return out
  }, [folders])

  const act = async (label, fn) => {
    setBusy(label); setError('')
    try { const r = await fn(); if (r) setEx(r) } catch (err) { setError(err.message) }
    setBusy('')
  }

  if (!ex || !child) return <p>{error || 'Načítám…'}</p>

  const inSetup = ex.phase === 'materials' || ex.phase === 'plan'
  const phaseIdx = PHASES.findIndex((p) => p.key === ex.phase)
  const next = NEXT_PHASE[ex.phase]
  const backUrl = `/child/${ex.child_id}${ex.folder_id ? `?folder=${ex.folder_id}` : ''}`

  const generatePlan = () => {
    if (ex.plan && !inSetup && !confirm('Nový tutoriál smaže dosavadní konverzaci a začne se znovu. Pokračovat?')) return
    act('plan', async () => {
      if (note !== ex.parent_note) await api.updateExercise(ex.id, { parent_note: note })
      return api.createPlan(ex.id)
    })
  }

  const chatEl = (
    <Chat
      exercise={ex}
      childName={child.name}
      setError={setError}
      onMessages={(msgs) => setEx((e) => ({ ...e, messages: [...e.messages, ...msgs] }))}
    />
  )

  const adultPanel = (
    <div className="adult-panel">
      <section className="card">
        <h3>📄 Materiály</h3>
        <Materials exercise={ex} editable={inSetup} onChange={load} setError={setError} />
        {!inSetup && <p className="muted small">Materiály jsou během výuky zamčené. Pro změnu vytvoř nový plán.</p>}
      </section>

      <section className="card">
        <h3>🗺️ Tutoriál</h3>
        <label>
          Poznámka pro asistenta <span className="muted">(nepovinné – na co se zaměřit, co dítě už umí…)</span>
          <textarea
            rows={2}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            onBlur={() => note !== ex.parent_note && act('', () => api.updateExercise(ex.id, { parent_note: note }))}
          />
        </label>
        <div className="row">
          <button className="btn primary" onClick={generatePlan} disabled={!!busy || ex.materials.length === 0}>
            {busy === 'plan' ? 'Vytvářím tutoriál… (1–3 minuty)' : ex.plan ? '🔄 Vytvořit tutoriál znovu' : '✨ Vytvořit tutoriál'}
          </button>
          {ex.materials.length === 0 && <span className="muted">Nejdřív nahraj materiály.</span>}
        </div>
        {ex.plan && (
          <div className="plan">
            <Markdown>{ex.plan}</Markdown>
            <p className="muted small">Obsah vytvořila AI. Před výukou ho prosím zkontroluj.</p>
          </div>
        )}
      </section>

      {ex.plan && (
        <section className="card">
          <h3>🛠️ Kontext pro LLM <span className="muted">(ladění)</span></h3>
          <button className="btn" onClick={async () => setContext(context ? null : await api.getContext(ex.id))}>
            {context ? 'Skrýt' : 'Zobrazit, co se pošle do LLM'}
          </button>
          {context && <pre className="context">{JSON.stringify(context, null, 2)}</pre>}
        </section>
      )}
    </div>
  )

  return (
    <div className="exercise">
      <div className="exercise-header">
        <Link to={backUrl} className="back">← {ex.folder_path.length ? ex.folder_path.join(' / ') : 'Zpět'}</Link>
        <div className="title-row">
          {renaming ? (
            <InlineInput
              initial={ex.title}
              onSubmit={(t) => { setRenaming(false); act('', () => api.updateExercise(ex.id, { title: t })) }}
              onCancel={() => setRenaming(false)}
            />
          ) : (
            <h1 onDoubleClick={() => setRenaming(true)} title="Dvojklikem přejmenuješ">{ex.title}</h1>
          )}
          <div className="header-actions">
            <select
              value={ex.folder_id ?? ''}
              title="Přesunout do složky"
              onChange={(e) => act('', async () => {
                const v = e.target.value
                const r = await api.updateExercise(ex.id, v ? { folder_id: Number(v) } : { move_to_root: true })
                return r
              })}
            >
              <option value="">🏠 Bez složky</option>
              {folderOptions.map((o) => <option key={o.id} value={o.id}>📁 {o.label}</option>)}
            </select>
            <button className="icon-btn" title="Přejmenovat" onClick={() => setRenaming(true)}>✏️</button>
            <button
              className="icon-btn danger"
              title="Smazat cvičení"
              onClick={async () => {
                if (!confirm('Smazat cvičení včetně materiálů a konverzace?')) return
                await api.deleteExercise(ex.id); navigate(backUrl)
              }}
            >🗑</button>
          </div>
        </div>
        <ol className="stepper">
          {PHASES.map((p, i) => (
            <li key={p.key} className={i < phaseIdx ? 'done' : i === phaseIdx ? 'current' : ''}>
              <span>{p.icon}</span> {p.label}
            </li>
          ))}
        </ol>
      </div>

      {error && <div className="error">{error}</div>}

      {inSetup ? (
        <>
          {adultPanel}
          {next && ex.plan && (
            <div className="phase-cta">
              <button className="btn primary huge" disabled={!!busy} onClick={() => act('phase', () => api.setPhase(ex.id, next.phase))}>
                {busy === 'phase' ? 'Chvilku…' : `${next.label} (${child.name})`}
              </button>
            </div>
          )}
        </>
      ) : (
        <>
          {ex.tutorial ? (
            <Tutorial
              exerciseId={ex.id}
              tutorial={ex.tutorial}
              initialTab={ex.phase === 'test' ? 'test' : 'lessons'}
              chat={chatEl}
            />
          ) : chatEl}
          <div className="phase-bar">
            {next && (
              <button className="btn primary" disabled={!!busy} onClick={() => act('phase', () => api.setPhase(ex.id, next.phase))}>
                {busy === 'phase' ? 'Chvilku…' : next.label}
              </button>
            )}
            {ex.phase === 'test' && (
              <button className="btn" disabled={!!busy} onClick={() => act('phase', () => api.setPhase(ex.id, 'learning'))}>
                ↩ Zpět k výuce
              </button>
            )}
            <button className="btn ghost" onClick={() => setShowAdult(!showAdult)}>
              {showAdult ? 'Skrýt panel pro dospělé' : '👤 Pro dospělé (materiály, tutoriál)'}
            </button>
          </div>
          {showAdult && adultPanel}
        </>
      )}
    </div>
  )
}
