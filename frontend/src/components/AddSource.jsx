// Add a database by connection string or by uploading a file.
import { useState } from 'react'
import { addSource, uploadSource } from '../api.js'
import { maskPassword } from '../format.js'

const TABS = [['connect', 'Connection string'], ['upload', 'Upload file']]

export default function AddSource({ onAdded }) {
  const [tab, setTab] = useState('connect')
  const [text, setText] = useState('')
  const [file, setFile] = useState(null)
  const [loading, setLoading] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  async function submit(event) {
    event.preventDefault()
    setLoading(true)
    setError('')
    setMessage('')
    try {
      const added = await (tab === 'connect' ? addSource(text.trim()) : uploadSource(file))
      const from = tab === 'connect' ? ` from ${maskPassword(text.trim())}` : ''
      setMessage(`Added ${added.name}${from}`)
      setText('') // the password does not stay on screen
      onAdded()
    } catch (problem) {
      setError(maskPassword(problem.message))
    }
    setLoading(false)
  }

  return (
    <form className="add-source" onSubmit={submit}>
      <div className="tabs" role="tablist">
        {TABS.map(([key, label]) => (
          <button type="button" role="tab" key={key} aria-selected={tab === key}
            onClick={() => { setTab(key); setError(''); setMessage(''); setFile(null) }}>
            {label}
          </button>
        ))}
      </div>
      {tab === 'connect' ? (
        <input type="text" value={text} onChange={(event) => setText(event.target.value)}
          placeholder="postgresql://user:password@host/db" aria-label="Connection string"
          autoComplete="off" spellCheck="false" />
      ) : (
        <input type="file" accept=".csv,.sqlite,.db,.duckdb" aria-label="Data file"
          onChange={(event) => setFile(event.target.files[0] || null)} />
      )}
      <button type="submit" disabled={loading || (tab === 'connect' ? !text.trim() : !file)}>
        {tab === 'connect' ? 'Connect' : 'Upload'}
      </button>
      {loading && <p className="muted"><span className="spinner" /> Profiling the data…</p>}
      {message && <p className="success">{message}</p>}
      {error && <p className="problem" role="alert">{error}</p>}
    </form>
  )
}
