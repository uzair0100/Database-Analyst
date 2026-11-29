// Left panel: the connected databases and the button to add one.
import { useState } from 'react'
import AddSource from './AddSource.jsx'

export default function SourcesPanel({ sources, error, onAdded }) {
  const [adding, setAdding] = useState(false)

  return (
    <aside>
      <h2>Sources</h2>
      {error && <p className="problem">{error}</p>}
      {!error && sources.length === 0 && <p className="muted">No sources yet.</p>}
      <ul className="sources">
        {sources.map((source) => (
          <li key={source.name}>
            <strong>{source.name}</strong>
            <span className="badge">{source.engine}</span>
            <small>{source.tables} {source.tables === 1 ? 'table' : 'tables'}</small>
          </li>
        ))}
      </ul>
      <button onClick={() => setAdding(!adding)} aria-expanded={adding}>
        {adding ? 'Close' : '+ Add source'}
      </button>
      {adding && <AddSource onAdded={onAdded} />}
    </aside>
  )
}
