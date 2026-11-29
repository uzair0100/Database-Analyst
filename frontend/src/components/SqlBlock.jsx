// Collapsible "Show SQL": the query, where it ran, the attempts and a copy button.
import { useState } from 'react'

export default function SqlBlock({ result, sources }) {
  const [copied, setCopied] = useState('')
  const { sql, source, attempts } = result
  if (!sql && attempts.length === 0) return null
  const engine = sources.find((item) => item.name === source)?.engine
  const repaired = attempts.some((attempt) => attempt.error)

  function copy() {
    navigator.clipboard.writeText(sql).then(
      () => setCopied('Copied'),
      () => setCopied('Copy failed'),
    )
  }

  return (
    <details className="sql">
      <summary>Show SQL</summary>
      <p className="muted">
        Source: <strong>{source}</strong>{engine && ` (${engine})`} · Attempts: {attempts.length}
      </p>
      {sql && (
        <>
          <pre>{sql}</pre>
          <button onClick={copy}>{copied || 'Copy SQL'}</button>
        </>
      )}
      {repaired && (
        <ol>
          {attempts.map((attempt, i) => (
            <li key={i}>{attempt.error || 'worked'}</li>
          ))}
        </ol>
      )}
    </details>
  )
}
