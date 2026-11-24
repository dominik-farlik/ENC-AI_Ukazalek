import { useRef, useState } from 'react'
import { api } from '../api.js'

/** Nahrání materiálů: fotky stránek, PDF, textové soubory nebo vložený text. */
export default function Materials({ exercise, editable, onChange, setError }) {
  const fileRef = useRef(null)
  const [dragging, setDragging] = useState(false)
  const [busy, setBusy] = useState(false)
  const [text, setText] = useState('')
  const [showText, setShowText] = useState(false)

  const upload = async (files) => {
    if (!files?.length) return
    setBusy(true); setError('')
    try { await api.uploadMaterials(exercise.id, files); await onChange() } catch (e) { setError(e.message) }
    setBusy(false)
  }

  const addText = async () => {
    if (!text.trim()) return
    setBusy(true); setError('')
    try {
      await api.addTextMaterial(exercise.id, text, 'Vložený text')
      setText(''); setShowText(false); await onChange()
    } catch (e) { setError(e.message) }
    setBusy(false)
  }

  const remove = async (m) => {
    if (!confirm(`Odebrat „${m.original_name}“?`)) return
    try { await api.deleteMaterial(m.id); await onChange() } catch (e) { setError(e.message) }
  }

  return (
    <div className="materials">
      <div className="material-grid">
        {exercise.materials.map((m) => (
          <div key={m.id} className="material">
            {m.kind === 'image' ? (
              <a href={api.materialUrl(m.id)} target="_blank" rel="noreferrer">
                <img src={api.materialUrl(m.id)} alt={m.original_name} />
              </a>
            ) : m.kind === 'text' ? (
              <div className="material-text">{m.text_content}</div>
            ) : (
              <a className="material-file" href={api.materialUrl(m.id)} target="_blank" rel="noreferrer">📄 PDF</a>
            )}
            <div className="material-name" title={m.original_name}>{m.original_name}</div>
            {editable && <button className="icon-btn danger corner" title="Odebrat" onClick={() => remove(m)}>✕</button>}
          </div>
        ))}
      </div>

      {editable && (
        <>
          <div
            className={`dropzone ${dragging ? 'dragging' : ''}`}
            onClick={() => fileRef.current?.click()}
            onDragOver={(e) => { e.preventDefault(); setDragging(true) }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => { e.preventDefault(); setDragging(false); upload(e.dataTransfer.files) }}
          >
            {busy ? 'Nahrávám…' : '📷 Přetáhni sem fotky stránek učebnice / pracovních listů, nebo klikni'}
            <input
              ref={fileRef}
              type="file"
              multiple
              accept="image/*,application/pdf,text/plain"
              hidden
              onChange={(e) => { upload(e.target.files); e.target.value = '' }}
            />
          </div>
          {showText ? (
            <div className="paste-text">
              <textarea rows={6} autoFocus value={text} onChange={(e) => setText(e.target.value)} placeholder="Vlož text látky…" />
              <div className="row">
                <button className="btn primary" onClick={addText} disabled={busy || !text.trim()}>Přidat text</button>
                <button className="btn" onClick={() => setShowText(false)}>Zrušit</button>
              </div>
            </div>
          ) : (
            <button className="btn" onClick={() => setShowText(true)}>✍️ Vložit text</button>
          )}
        </>
      )}
    </div>
  )
}
