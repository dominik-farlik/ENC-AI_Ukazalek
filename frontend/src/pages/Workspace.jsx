import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api, buildTree, folderPath, phaseInfo } from '../api.js'
import FolderTree from '../components/FolderTree.jsx'
import InlineInput from '../components/InlineInput.jsx'

export default function Workspace() {
  const { childId } = useParams()
  const [params, setParams] = useSearchParams()
  const navigate = useNavigate()
  const selectedId = params.get('folder') ? Number(params.get('folder')) : null

  const [child, setChild] = useState(null)
  const [folders, setFolders] = useState([])
  const [exercises, setExercises] = useState([])
  const [error, setError] = useState('')
  const [creatingFolder, setCreatingFolder] = useState(false)
  const [newTitle, setNewTitle] = useState('')

  const load = async () => {
    try {
      const [c, f, e] = await Promise.all([
        api.getChild(childId), api.listFolders(childId), api.listExercises(childId),
      ])
      setChild(c); setFolders(f); setExercises(e)
    } catch (err) { setError(err.message) }
  }
  useEffect(() => { load() }, [childId])

  const { roots, byId } = useMemo(() => buildTree(folders), [folders])
  const counts = useMemo(() => {
    const m = new Map()
    exercises.forEach((e) => e.folder_id != null && m.set(e.folder_id, (m.get(e.folder_id) ?? 0) + 1))
    return m
  }, [exercises])

  const select = (id) => setParams(id == null ? {} : { folder: String(id) })
  const run = (fn) => async (...args) => {
    setError('')
    try { await fn(...args); await load() } catch (err) { setError(err.message) }
  }

  const createFolder = run((parentId, name) => api.createFolder(childId, { name, parent_id: parentId }))
  const renameFolder = run((id, name) => api.updateFolder(id, { name }))
  const deleteFolder = run(async (node) => {
    if (!confirm(`Smazat složku „${node.name}“ včetně všech podsložek a cvičení?`)) return
    await api.deleteFolder(node.id)
    if (selectedId != null && folderPath(byId, selectedId).some((f) => f.id === node.id)) select(node.parent_id)
  })

  const createExercise = async (e) => {
    e.preventDefault()
    if (!newTitle.trim()) return
    try {
      const ex = await api.createExercise(childId, { title: newTitle.trim(), folder_id: selectedId })
      navigate(`/exercise/${ex.id}`)
    } catch (err) { setError(err.message) }
  }

  if (!child) return <p>{error || 'Načítám…'}</p>

  const path = folderPath(byId, selectedId)
  const subfolders = selectedId == null ? roots : byId.get(selectedId)?.children ?? []
  const here = exercises.filter((e) => e.folder_id === selectedId)

  return (
    <div className="workspace">
      <aside className="sidebar">
        <div className="child-header">
          <div className="avatar small">{child.name.slice(0, 1).toUpperCase()}</div>
          <div>
            <strong>{child.name}</strong>
            <div className="muted">{child.age} let · <Link to="/">změnit</Link></div>
          </div>
        </div>
        <FolderTree
          roots={roots}
          selectedId={selectedId}
          counts={counts}
          onSelect={select}
          onCreate={createFolder}
          onRename={renameFolder}
          onDelete={deleteFolder}
        />
      </aside>

      <section className="main-pane">
        <div className="breadcrumb">
          <a onClick={() => select(null)}>🏠 Vše</a>
          {path.map((f) => (
            <span key={f.id}> / <a onClick={() => select(f.id)}>{f.name}</a></span>
          ))}
        </div>
        {error && <div className="error">{error}</div>}

        <div className="tiles">
          {subfolders.map((f) => (
            <div key={f.id} className="tile folder" onClick={() => select(f.id)}>
              <div className="tile-icon">📁</div>
              <div>{f.name}</div>
            </div>
          ))}
          {creatingFolder ? (
            <div className="tile folder">
              <InlineInput
                placeholder={path.length === 0 ? 'např. 6. ročník' : path.length === 1 ? 'např. Matematika' : 'např. Zlomky'}
                onSubmit={(n) => { setCreatingFolder(false); createFolder(selectedId, n) }}
                onCancel={() => setCreatingFolder(false)}
              />
            </div>
          ) : (
            <div className="tile add" onClick={() => setCreatingFolder(true)}>
              <div className="tile-icon">➕</div>
              <div>Nová složka</div>
            </div>
          )}
        </div>

        <h2>Cvičení {path.length > 0 && <span className="muted">v „{path.at(-1).name}“</span>}</h2>
        <form className="new-exercise" onSubmit={createExercise}>
          <input
            placeholder="Název nového cvičení, např. Stavba buňky"
            value={newTitle}
            onChange={(e) => setNewTitle(e.target.value)}
          />
          <button className="btn primary" type="submit" disabled={!newTitle.trim()}>Nové cvičení</button>
        </form>

        {here.length === 0 ? (
          <p className="muted">Zatím tu nejsou žádná cvičení.</p>
        ) : (
          <div className="exercise-list">
            {here.map((e) => {
              const p = phaseInfo(e.phase)
              return (
                <Link key={e.id} to={`/exercise/${e.id}`} className="exercise-card">
                  <span className="exercise-title">{e.title}</span>
                  <span className={`phase-badge phase-${e.phase}`}>{p.icon} {p.label}</span>
                </Link>
              )
            })}
          </div>
        )}
      </section>
    </div>
  )
}
