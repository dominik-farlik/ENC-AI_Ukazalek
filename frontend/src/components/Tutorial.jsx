import { useEffect, useMemo, useState } from 'react'
import { speak } from './Chat.jsx'

const LETTERS = 'ABCDE'

/** Postup dítěte se ukládá v prohlížeči; nový tutoriál (jiný obsah) začíná od začátku. */
function useSavedState(exerciseId, tutorial) {
  const key = `ukazalek-tutorial-${exerciseId}`
  const sig = useMemo(() => `${tutorial.title}|${tutorial.lessons.length}|${tutorial.test.length}|${tutorial.cards.length}`, [tutorial])
  const [state, setState] = useState(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(key))
      if (saved?.sig === sig) return saved.state
    } catch { /* poškozený záznam */ }
    return { lesson: 0, lessonAnswers: {}, revealed: {}, cards: {}, testAnswers: {}, graded: false }
  })
  useEffect(() => { localStorage.setItem(key, JSON.stringify({ sig, state })) }, [key, sig, state])
  return [state, (patch) => setState((s) => ({ ...s, ...(typeof patch === 'function' ? patch(s) : patch) }))]
}

function rating(score, total) {
  const pct = total ? score / total : 0
  if (pct >= 0.9) return '🏆 Skvělé! Jsi expert.'
  if (pct >= 0.7) return '🌟 Dobrá práce! Zopakuj si své chyby.'
  if (pct >= 0.5) return '💪 Základ máš. Projdi ještě mise a kartičky.'
  return '📚 Ještě si procvič učivo, zvládneš to.'
}

function Choices({ options, selected, correct, showResult, onPick, disabled }) {
  return (
    <div className="tut-choices">
      {options.map((o, j) => {
        const cls = [
          'tut-choice',
          selected === j && 'selected',
          showResult && j === correct && 'correct',
          showResult && selected === j && j !== correct && 'wrong',
        ].filter(Boolean).join(' ')
        return (
          <button key={j} className={cls} disabled={disabled} onClick={() => onPick(j)}>
            {LETTERS[j]}) {o}
          </button>
        )
      })}
    </div>
  )
}

function Demo({ demo }) {
  const [i, setI] = useState(0)
  const [pick, setPick] = useState(-1)
  const c = demo.cases[i]
  return (
    <div className="tut-demo">
      <h3>🎛️ {demo.title}</h3>
      {demo.intro && <p>{demo.intro}</p>}
      <div className="tut-mini">
        <p><b>Případ {i + 1} z {demo.cases.length}</b></p>
        <p>{c.text}</p>
        <div className="tut-choices">
          {demo.categories.map((cat, j) => (
            <button key={j} className={`tut-choice ${pick === j ? 'selected' : ''}`} onClick={() => setPick(j)}>{cat}</button>
          ))}
        </div>
        {pick >= 0 && (
          <div className={`tut-feedback ${pick === c.answer ? 'ok' : 'bad'}`}>
            <b>{pick === c.answer ? 'Výborně!' : `To ještě nevyšlo. Správně je ${demo.categories[c.answer]}.`}</b> {c.explanation}
          </div>
        )}
        <button className="tut-btn secondary" onClick={() => { setI((i + 1) % demo.cases.length); setPick(-1) }}>Další případ ↻</button>
      </div>
    </div>
  )
}

function Lessons({ t, st, set, goTo }) {
  const idx = Math.min(st.lesson, t.lessons.length - 1)
  const l = t.lessons[idx]
  const n = t.lessons.length
  const picked = st.lessonAnswers[idx]
  const revealed = !!st.revealed[idx]
  const last = idx === n - 1
  const move = (i) => { set({ lesson: i }); window.scrollTo({ top: 0, behavior: 'smooth' }) }
  return (
    <article className="tut-card">
      <div className="tut-eyebrow">Mise {idx + 1} z {n} · ⏱ {l.minutes} min</div>
      <div className="tut-track"><div className="tut-fill" style={{ width: `${((idx + 1) / n) * 100}%` }} /></div>
      <h2>{l.title}</h2>
      {l.subtitle && <p className="tut-meta">{l.subtitle}</p>}
      {l.scene && <div className="tut-illustration">{l.scene}</div>}
      <p className="tut-intro">
        {l.intro}{' '}
        <button className="tut-speak" title="Přečíst nahlas" onClick={() => speak(`${l.title}. ${l.intro}`)}>🔊</button>
      </p>
      {l.points.length > 0 && (
        <div className="tut-grid">
          {l.points.map((p, i) => (
            <div key={i} className="tut-mini"><b>{p.emoji} {p.term}</b>{p.text}</div>
          ))}
        </div>
      )}
      {l.example && <div className="tut-callout green"><b>🏠 Ze života:</b> {l.example}</div>}
      {l.diagram && <pre className="tut-diagram">{l.diagram}</pre>}
      {l.callout && <div className="tut-callout"><b>{l.callout.title}</b> {l.callout.text}</div>}
      {l.demo && <Demo key={idx} demo={l.demo} />}

      <h3>🎯 Kontrolní otázka</h3>
      <p><strong>{l.question.question}</strong></p>
      <Choices
        options={l.question.options}
        selected={picked}
        correct={l.question.correct}
        showResult={revealed}
        onPick={(j) => set((s) => ({ lessonAnswers: { ...s.lessonAnswers, [idx]: j } }))}
      />
      <button className="tut-btn secondary" onClick={() => set((s) => ({ revealed: { ...s.revealed, [idx]: !revealed } }))}>
        {revealed ? 'Skrýt správnou odpověď' : 'Zobrazit správnou odpověď'}
      </button>
      {revealed && (
        <div className={`tut-feedback ${picked === l.question.correct ? 'ok' : 'bad'}`}>
          <b>Správně je {LETTERS[l.question.correct]}.</b> {l.question.explanation}
        </div>
      )}

      <div className="tut-controls">
        <button className="tut-btn secondary" disabled={idx === 0} onClick={() => move(idx - 1)}>← Zpět</button>
        <button className="tut-btn orange" onClick={() => (last ? goTo('cards') : move(idx + 1))}>
          {last ? 'Přejít na kartičky →' : 'Další mise →'}
        </button>
      </div>
    </article>
  )
}

function Cards({ t, st, set, goTo }) {
  const [all, setAll] = useState(false)
  const topics = [...new Set(t.cards.map((c) => c.topic || 'Otázky'))]
  return (
    <div className="tut-card">
      <div className="tut-eyebrow">{t.cards.length} kartiček · trénink paměti</div>
      <h2>🧠 Otázky s ukrytou odpovědí</h2>
      <p>Nejdřív si odpověz sám, potom klikni. Odpověď můžeš znovu skrýt.</p>
      <button className="tut-btn secondary" onClick={() => { setAll(!all); set({ cards: {} }) }}>
        {all ? 'Skrýt všechny odpovědi' : 'Zobrazit všechny odpovědi'}
      </button>
      {topics.map((topic) => (
        <div key={topic}>
          <h3>{topic}</h3>
          {t.cards.map((c, i) => (c.topic || 'Otázky') !== topic ? null : (
            <div key={i} className="tut-qcard">
              <b>{c.question}</b><br />
              <button onClick={() => { setAll(false); set((s) => ({ cards: { ...s.cards, [i]: !(all || s.cards[i]) } })) }}>
                {all || st.cards[i] ? 'Skrýt odpověď' : 'Zobrazit správnou odpověď'}
              </button>
              {(all || st.cards[i]) && <div className="tut-answer">{c.answer}</div>}
            </div>
          ))}
        </div>
      ))}
      <div className="tut-controls">
        <button className="tut-btn secondary" onClick={() => goTo('lessons')}>← K misím</button>
        <button className="tut-btn orange" onClick={() => goTo('test')}>Jdu na písemku →</button>
      </div>
    </div>
  )
}

function Test({ t, st, set, goTo }) {
  const total = t.test.length
  const answered = Object.keys(st.testAnswers).length
  const score = t.test.reduce((a, q, i) => a + (st.testAnswers[i] === q.correct ? 1 : 0), 0)
  const top = () => window.scrollTo({ top: 0, behavior: 'smooth' })
  return (
    <div className="tut-card">
      <div className="tut-eyebrow">Závěrečný test · {total} bodů</div>
      <h2>📝 Cvičná písemka</h2>
      <p>Zvol jednu odpověď u každé otázky. Po vyhodnocení uvidíš vysvětlení správných i chybných odpovědí.</p>
      {st.graded && (
        <div className="tut-result" role="status">
          <div className="tut-big">{score} / {total} bodů ({Math.round((score / total) * 100)} %)</div>
          <p>{rating(score, total)}</p>
        </div>
      )}
      <div className="tut-meter">Vyplněno {answered} / {total}</div>
      <div className="tut-track"><div className="tut-fill" style={{ width: `${(answered / total) * 100}%` }} /></div>
      {t.test.map((q, i) => (
        <section key={i} className="tut-qcard">
          <div className="tut-qlabel">{i + 1}. {q.question}</div>
          <Choices
            options={q.options}
            selected={st.testAnswers[i]}
            correct={q.correct}
            showResult={st.graded}
            disabled={st.graded}
            onPick={(j) => set((s) => ({ testAnswers: { ...s.testAnswers, [i]: j } }))}
          />
          {st.graded && (
            <div className={`tut-feedback ${st.testAnswers[i] === q.correct ? 'ok' : 'bad'}`}>
              <b>{st.testAnswers[i] === q.correct ? '✓ Správně' : `✕ Správně je ${LETTERS[q.correct]}`}</b>
              {q.explanation && <> · {q.explanation}</>}
            </div>
          )}
        </section>
      ))}
      {st.graded ? (
        <div className="tut-controls">
          <button className="tut-btn orange" onClick={() => { set({ testAnswers: {}, graded: false }); top() }}>↻ Opakovat písemku</button>
          <button className="tut-btn secondary" onClick={() => goTo('summary')}>Přejít na tahák →</button>
        </div>
      ) : (
        <>
          <button className="tut-btn orange" disabled={answered < total} onClick={() => { set({ graded: true }); top() }}>
            Vyhodnotit písemku ({answered}/{total})
          </button>
          <p className="tut-subtle">Vyhodnocení se odemkne po vyplnění všech {total} otázek.</p>
        </>
      )}
    </div>
  )
}

function Summary({ t, goTo }) {
  return (
    <div className="tut-card">
      <div className="tut-eyebrow">Rychlé opakování</div>
      <h2>📌 Co si musíš zapamatovat</h2>
      <div className="tut-grid">
        {t.summary.map((f, i) => <div key={i} className="tut-mini"><b>{i + 1}.</b>{f}</div>)}
      </div>
      <button className="tut-btn secondary" onClick={() => speak(t.summary.join('. '))}>🔊 Přečíst nahlas</button>
      <div className="tut-controls">
        <button className="tut-btn secondary" onClick={() => goTo('cards')}>← Kartičky</button>
        <button className="tut-btn orange" onClick={() => goTo('test')}>Písemka →</button>
      </div>
    </div>
  )
}

/** Interaktivní tutoriál ve stylu „výukové expedice“ – vykresluje JSON z backendu. */
export default function Tutorial({ exerciseId, tutorial: t, initialTab = 'lessons', chat }) {
  const [tab, setTab] = useState(initialTab)
  const [st, set] = useSavedState(exerciseId, t)
  useEffect(() => { setTab(initialTab) }, [initialTab])
  const goTo = (x) => { setTab(x); window.scrollTo({ top: 0, behavior: 'smooth' }) }

  const tabs = [
    ['lessons', '🗺️ Mise'],
    t.cards.length > 0 && ['cards', '🧠 Kartičky'],
    t.test.length > 0 && ['test', '📝 Písemka'],
    t.summary.length > 0 && ['summary', '📌 Tahák'],
    chat && ['chat', '💬 Zeptej se'],
  ].filter(Boolean)

  const stats = [
    `${t.lessons.length} misí`,
    t.cards.length && `${t.cards.length} kartiček`,
    t.test.length && `${t.test.length} otázek v písemce`,
  ].filter(Boolean).join(' • ')

  return (
    <div className="tut">
      <header className="tut-hero">
        {t.badge && <span className="tut-badge">{t.badge}</span>}
        <div className="tut-stars">{t.emoji}</div>
        <h1>{t.title}</h1>
        <p>{stats}</p>
      </header>
      <nav className="tut-tabs">
        {tabs.map(([k, label]) => (
          <button key={k} aria-selected={tab === k} onClick={() => goTo(k)}>{label}</button>
        ))}
      </nav>
      {tab === 'lessons' && <Lessons t={t} st={st} set={set} goTo={goTo} />}
      {tab === 'cards' && <Cards t={t} st={st} set={set} goTo={goTo} />}
      {tab === 'test' && <Test t={t} st={st} set={set} goTo={goTo} />}
      {tab === 'summary' && <Summary t={t} goTo={goTo} />}
      {tab === 'chat' && <div className="tut-card tut-chat">{chat}</div>}
      {t.source_note && <p className="tut-footer">{t.source_note}</p>}
    </div>
  )
}
