// The only page: record a question with the microphone, send it to /ask_voice, show the answer.
// A simple test screen. Charts come in a later milestone.
import { useEffect, useRef, useState } from 'react'

const API = 'http://localhost:8000'
const SHOWN_ROWS = 20

export default function App() {
  const [health, setHealth] = useState('checking...')
  const [status, setStatus] = useState('idle') // idle, recording or working
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const recorder = useRef(null)

  // runs once when the page opens
  useEffect(() => {
    fetch(`${API}/health`)
      .then((response) => response.json())
      .then((data) => setHealth(data.status))
      .catch((problem) => setHealth(`backend not reachable (${problem.message})`))
  }, [])

  async function send(audio) {
    const form = new FormData()
    form.append('audio', audio, 'question.webm')
    try {
      const response = await fetch(`${API}/ask_voice`, { method: 'POST', body: form })
      const data = await response.json()
      if (!response.ok) throw new Error(data.detail || `error ${response.status}`)
      setResult(data)
    } catch (problem) {
      setError(`Could not get an answer: ${problem.message}`)
    }
    setStatus('idle')
  }

  async function start() {
    setError('')
    setResult(null)
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const chunks = []
      recorder.current = new MediaRecorder(stream)
      recorder.current.ondataavailable = (event) => chunks.push(event.data)
      recorder.current.onstop = () => {
        stream.getTracks().forEach((track) => track.stop()) // turns the microphone off
        send(new Blob(chunks, { type: recorder.current.mimeType }))
      }
      recorder.current.start()
      setStatus('recording')
    } catch (problem) {
      setError(`Cannot use the microphone: ${problem.message}`)
    }
  }

  function stop() {
    setStatus('working')
    recorder.current.stop()
  }

  return (
    <main>
      <h1>Voice Data Analyst</h1>
      <p>Backend health: {health}</p>

      <button onClick={status === 'recording' ? stop : start} disabled={status === 'working'}>
        {status === 'recording' ? 'Stop and ask' : 'Speak a question'}
      </button>
      <p role="status">
        {status === 'recording' && 'Recording... press the button when you finish.'}
        {status === 'working' && 'Working on it...'}
      </p>
      {error && <p role="alert">{error}</p>}
      {result && <Answer result={result} />}
    </main>
  )
}

function Answer({ result }) {
  return (
    <section>
      <p><strong>Heard:</strong> {result.transcript || '(nothing)'}</p>
      <p><strong>Corrected:</strong> {result.corrected_text || '(nothing)'}</p>
      {result.corrections.length > 0 ? (
        <ul>
          {result.corrections.map((c, i) => (
            <li key={i}>{c.heard} → {c.corrected} (score {c.score})</li>
          ))}
        </ul>
      ) : (
        <p><small>No words were corrected.</small></p>
      )}
      <p><strong>Answer:</strong> {result.summary_text}</p>
      {result.action === 'clarify' && result.options && (
        <ul>
          {result.options.map((option) => <li key={option}>{option}</li>)}
        </ul>
      )}
      {result.audio_url && <audio controls autoPlay src={API + result.audio_url} />}
      <p>
        <small>
          action: {result.action}
          {result.source && `, source: ${result.source}`}
          {result.refused_by && `, refused by: ${result.refused_by}`}
        </small>
      </p>
      <p>
        <small>
          timings (s):{' '}
          {Object.entries(result.timings).map(([stage, s]) => `${stage} ${s.toFixed(2)}`).join(' · ')}
        </small>
      </p>
      {result.sql && <pre>{result.sql}</pre>}
      {result.columns.length > 0 && <Table columns={result.columns} rows={result.rows} />}
    </section>
  )
}

function Table({ columns, rows }) {
  return (
    <>
      <table>
        <thead>
          <tr>{columns.map((name, i) => <th key={i}>{name}</th>)}</tr>
        </thead>
        <tbody>
          {rows.slice(0, SHOWN_ROWS).map((row, r) => (
            <tr key={r}>{row.map((value, i) => <td key={i}>{String(value)}</td>)}</tr>
          ))}
        </tbody>
      </table>
      {rows.length > SHOWN_ROWS && <p>Showing {SHOWN_ROWS} of {rows.length} rows.</p>}
    </>
  )
}
