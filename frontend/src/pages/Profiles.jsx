import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api.js'

const thisYear = new Date().getFullYear()

export default function Profiles() {
  const [children, setChildren] = useState(null)
  const [name, setName] = useState('')
  const [birthYear, setBirthYear] = useState('')
  const [notes, setNotes] = useState('')
  const [error, setError] = useState('')
  const navigate = useNavigate()

  const load = () => api.listChildren().then(setChildren).catch((e) => setError(e.message))
  useEffect(() => { load() }, [])

  const submit = async (e) => {
    e.preventDefault()
    setError('')
    try {
      const child = await api.createChild({ name: name.trim(), birth_year: Number(birthYear), notes })
      navigate(`/child/${child.id}`)
    } catch (err) {
      setError(err.message)
    }
  }

  const remove = async (child) => {
    if (!confirm(`Opravdu smazat profil „${child.name}“ včetně všech složek a cvičení?`)) return
    await api.deleteChild(child.id)
    load()
  }

  return (
    <div className="profiles">
      <h1>Kdo se bude učit?</h1>

      {children?.length > 0 && (
        <div className="profile-grid">
          {children.map((c) => (
            <div key={c.id} className="profile-card" onClick={() => navigate(`/child/${c.id}`)}>
              <div className="avatar">{c.name.slice(0, 1).toUpperCase()}</div>
              <div className="profile-name">{c.name}</div>
              <div className="muted">{c.age} let</div>
              <button
                className="icon-btn danger corner"
                title="Smazat profil"
                onClick={(e) => { e.stopPropagation(); remove(c) }}
              >🗑</button>
            </div>
          ))}
        </div>
      )}

      <form className="card form" onSubmit={submit}>
        <h2>Nový profil dítěte</h2>
        <p className="muted">
          Jméno a rok narození pomohou asistentovi přizpůsobit výklad věku dítěte.
        </p>
        <label>
          Jméno
          <input value={name} onChange={(e) => setName(e.target.value)} required maxLength={100} />
        </label>
        <label>
          Rok narození
          <input
            type="number"
            min={1990}
            max={thisYear}
            value={birthYear}
            onChange={(e) => setBirthYear(e.target.value)}
            required
          />
        </label>
        <label>
          Poznámky pro asistenta <span className="muted">(nepovinné)</span>
          <textarea
            rows={3}
            placeholder="např. lépe rozumí obrázkům, má rád fotbal, potřebuje krátké věty…"
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
          />
        </label>
        {error && <div className="error">{error}</div>}
        <button className="btn primary" type="submit">Vytvořit profil</button>
      </form>
    </div>
  )
}
