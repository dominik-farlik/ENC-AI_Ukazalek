import { useEffect, useRef, useState } from 'react'
import Markdown from 'react-markdown'
import { api } from '../api.js'

/** Předčítání textu nahlas (Web Speech API, čeština). */
export function speak(text) {
  if (!('speechSynthesis' in window)) return
  window.speechSynthesis.cancel()
  const u = new SpeechSynthesisUtterance(text.replace(/[*_#>`]/g, ''))
  u.lang = 'cs-CZ'
  u.rate = 0.9
  window.speechSynthesis.speak(u)
}

export default function Chat({ exercise, childName, onMessages, setError }) {
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [pending, setPending] = useState(null)
  const endRef = useRef(null)
  const visible = exercise.messages.filter((m) => m.visible)

  useEffect(() => { endRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [visible.length, pending])

  const send = async (e) => {
    e.preventDefault()
    const content = input.trim()
    if (!content || sending) return
    setSending(true); setError(''); setPending(content); setInput('')
    try {
      const turn = await api.sendMessage(exercise.id, content)
      onMessages([turn.user_message, turn.assistant_message])
    } catch (err) {
      setError(err.message); setInput(content)
    }
    setPending(null); setSending(false)
  }

  return (
    <div className="chat">
      <div className="messages">
        {visible.map((m) => (
          <div key={m.id} className={`bubble ${m.role}`}>
            {m.role === 'assistant' && (
              <button className="icon-btn speak" title="Přečíst nahlas" onClick={() => speak(m.content)}>🔊</button>
            )}
            <div className="bubble-author">{m.role === 'assistant' ? '👉 Ukazálek' : childName}</div>
            <Markdown>{m.content}</Markdown>
          </div>
        ))}
        {pending && (
          <>
            <div className="bubble user"><div className="bubble-author">{childName}</div>{pending}</div>
            <div className="bubble assistant typing">Ukazálek přemýšlí…</div>
          </>
        )}
        <div ref={endRef} />
      </div>
      {exercise.phase !== 'done' && (
        <form className="chat-input" onSubmit={send}>
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Napiš odpověď…"
            disabled={sending}
            autoFocus
          />
          <button className="btn primary big" type="submit" disabled={sending || !input.trim()}>Poslat</button>
        </form>
      )}
    </div>
  )
}
