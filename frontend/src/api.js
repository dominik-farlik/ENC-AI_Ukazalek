async function request(path, { method = 'GET', json, body } = {}) {
  const opts = { method, headers: {} }
  if (json !== undefined) {
    opts.headers['Content-Type'] = 'application/json'
    opts.body = JSON.stringify(json)
  } else if (body) {
    opts.body = body
  }
  const res = await fetch(`/api${path}`, opts)
  if (!res.ok) {
    let detail = res.statusText
    try {
      const data = await res.json()
      detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail)
    } catch { /* bez těla */ }
    throw new Error(detail)
  }
  return res.status === 204 ? null : res.json()
}

export const api = {
  // děti
  listChildren: () => request('/children'),
  createChild: (data) => request('/children', { method: 'POST', json: data }),
  getChild: (id) => request(`/children/${id}`),
  updateChild: (id, data) => request(`/children/${id}`, { method: 'PATCH', json: data }),
  deleteChild: (id) => request(`/children/${id}`, { method: 'DELETE' }),

  // složky
  listFolders: (childId) => request(`/children/${childId}/folders`),
  createFolder: (childId, data) => request(`/children/${childId}/folders`, { method: 'POST', json: data }),
  updateFolder: (id, data) => request(`/folders/${id}`, { method: 'PATCH', json: data }),
  deleteFolder: (id) => request(`/folders/${id}`, { method: 'DELETE' }),

  // cvičení
  listExercises: (childId) => request(`/children/${childId}/exercises`),
  createExercise: (childId, data) => request(`/children/${childId}/exercises`, { method: 'POST', json: data }),
  getExercise: (id) => request(`/exercises/${id}`),
  updateExercise: (id, data) => request(`/exercises/${id}`, { method: 'PATCH', json: data }),
  deleteExercise: (id) => request(`/exercises/${id}`, { method: 'DELETE' }),

  // materiály
  uploadMaterials: (id, files) => {
    const fd = new FormData()
    for (const f of files) fd.append('files', f)
    return request(`/exercises/${id}/materials`, { method: 'POST', body: fd })
  },
  addTextMaterial: (id, text, name) =>
    request(`/exercises/${id}/materials/text`, { method: 'POST', json: { text, name } }),
  deleteMaterial: (id) => request(`/materials/${id}`, { method: 'DELETE' }),
  materialUrl: (id) => `/api/materials/${id}/file`,

  // LLM
  createPlan: (id) => request(`/exercises/${id}/plan`, { method: 'POST' }),
  setPhase: (id, phase) => request(`/exercises/${id}/phase`, { method: 'POST', json: { phase } }),
  sendMessage: (id, content) => request(`/exercises/${id}/messages`, { method: 'POST', json: { content } }),
  getContext: (id) => request(`/exercises/${id}/context`),
}

export const PHASES = [
  { key: 'materials', label: 'Materiály', icon: '📄' },
  { key: 'plan', label: 'Plán', icon: '🗺️' },
  { key: 'learning', label: 'Výuka', icon: '💡' },
  { key: 'test', label: 'Test', icon: '🧪' },
  { key: 'done', label: 'Hotovo', icon: '⭐' },
]

export const phaseInfo = (key) => PHASES.find((p) => p.key === key) ?? PHASES[0]

/** Sestaví strom z plochého seznamu složek. */
export function buildTree(folders) {
  const byId = new Map(folders.map((f) => [f.id, { ...f, children: [] }]))
  const roots = []
  for (const f of byId.values()) {
    const parent = f.parent_id != null ? byId.get(f.parent_id) : null
    ;(parent ? parent.children : roots).push(f)
  }
  const sort = (arr) => {
    arr.sort((a, b) => a.name.localeCompare(b.name, 'cs', { numeric: true }))
    arr.forEach((n) => sort(n.children))
  }
  sort(roots)
  return { roots, byId }
}

export function folderPath(byId, id) {
  const path = []
  let cur = id != null ? byId.get(id) : null
  while (cur) {
    path.unshift(cur)
    cur = cur.parent_id != null ? byId.get(cur.parent_id) : null
  }
  return path
}
