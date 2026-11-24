import { useState } from 'react'
import InlineInput from './InlineInput.jsx'

/**
 * Strom zanořitelných složek (ročník / předmět / téma …).
 * Callbacky: onSelect(id|null), onCreate(parentId|null, name), onRename(id, name), onDelete(node)
 */
export default function FolderTree({ roots, selectedId, counts, onSelect, onCreate, onRename, onDelete }) {
  const [creatingRoot, setCreatingRoot] = useState(false)
  return (
    <nav className="tree">
      <div
        className={`tree-row ${selectedId == null ? 'selected' : ''}`}
        onClick={() => onSelect(null)}
      >
        <span className="tree-toggle" />
        <span className="tree-name">🏠 Vše</span>
        <span className="tree-actions">
          <button className="icon-btn" title="Nová složka" onClick={(e) => { e.stopPropagation(); setCreatingRoot(true) }}>➕</button>
        </span>
      </div>
      {creatingRoot && (
        <div className="tree-row" style={{ paddingLeft: 28 }}>
          <InlineInput
            placeholder="např. 6. ročník"
            onSubmit={(n) => { setCreatingRoot(false); onCreate(null, n) }}
            onCancel={() => setCreatingRoot(false)}
          />
        </div>
      )}
      {roots.map((n) => (
        <Node key={n.id} node={n} depth={1} {...{ selectedId, counts, onSelect, onCreate, onRename, onDelete }} />
      ))}
    </nav>
  )
}

function Node({ node, depth, selectedId, counts, onSelect, onCreate, onRename, onDelete }) {
  const [open, setOpen] = useState(true)
  const [renaming, setRenaming] = useState(false)
  const [creating, setCreating] = useState(false)
  const pad = { paddingLeft: depth * 16 }
  const count = counts.get(node.id) ?? 0

  return (
    <>
      <div className={`tree-row ${selectedId === node.id ? 'selected' : ''}`} style={pad} onClick={() => onSelect(node.id)}>
        <span className="tree-toggle" onClick={(e) => { e.stopPropagation(); setOpen(!open) }}>
          {node.children.length > 0 ? (open ? '▾' : '▸') : ''}
        </span>
        {renaming ? (
          <InlineInput
            initial={node.name}
            onSubmit={(n) => { setRenaming(false); if (n !== node.name) onRename(node.id, n) }}
            onCancel={() => setRenaming(false)}
          />
        ) : (
          <span className="tree-name">📁 {node.name}{count > 0 && <span className="badge">{count}</span>}</span>
        )}
        <span className="tree-actions">
          <button className="icon-btn" title="Nová podsložka" onClick={(e) => { e.stopPropagation(); setOpen(true); setCreating(true) }}>➕</button>
          <button className="icon-btn" title="Přejmenovat" onClick={(e) => { e.stopPropagation(); setRenaming(true) }}>✏️</button>
          <button className="icon-btn danger" title="Smazat" onClick={(e) => { e.stopPropagation(); onDelete(node) }}>🗑</button>
        </span>
      </div>
      {open && creating && (
        <div className="tree-row" style={{ paddingLeft: (depth + 1) * 16 + 12 }}>
          <InlineInput
            placeholder="název podsložky"
            onSubmit={(n) => { setCreating(false); onCreate(node.id, n) }}
            onCancel={() => setCreating(false)}
          />
        </div>
      )}
      {open && node.children.map((c) => (
        <Node key={c.id} node={c} depth={depth + 1} {...{ selectedId, counts, onSelect, onCreate, onRename, onDelete }} />
      ))}
    </>
  )
}
