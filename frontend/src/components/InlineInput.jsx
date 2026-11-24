import { useRef, useState } from 'react'

/** Malé inline pole pro pojmenování (Enter = uložit, Esc = zrušit). */
export default function InlineInput({ initial = '', placeholder, onSubmit, onCancel }) {
  const [value, setValue] = useState(initial)
  const done = useRef(false) // Enter + následný blur nesmí odeslat dvakrát
  const finish = (fn) => { if (!done.current) { done.current = true; fn() } }
  const submit = () => finish(() => (value.trim() ? onSubmit(value.trim()) : onCancel()))
  return (
    <input
      className="inline-input"
      autoFocus
      value={value}
      placeholder={placeholder}
      onChange={(e) => setValue(e.target.value)}
      onClick={(e) => e.stopPropagation()}
      onKeyDown={(e) => {
        if (e.key === 'Enter') submit()
        if (e.key === 'Escape') finish(onCancel)
      }}
      onBlur={submit}
    />
  )
}
