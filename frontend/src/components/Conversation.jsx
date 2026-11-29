// The list of cards, newest at the bottom, scrolled into view.
import { useEffect, useRef } from 'react'
import TurnCard from './TurnCard.jsx'

export default function Conversation({ turns, sources, busy, onChoose, onReplay }) {
  const end = useRef(null)

  useEffect(() => {
    // a short wait lets a new chart take its height first
    const timer = setTimeout(() => end.current?.scrollIntoView({ block: 'end' }), 100)
    return () => clearTimeout(timer)
  }, [turns])

  return (
    <div className="conversation" aria-live="polite">
      {turns.length === 0 && (
        <div className="empty">
          <h2>Ask a question about your data</h2>
          <p>Hold the microphone or the Space bar and speak, or type below.</p>
        </div>
      )}
      {turns.map((turn, i) => (
        <TurnCard key={turn.id} turn={turn} sources={sources} busy={busy}
          latest={i === turns.length - 1} onChoose={onChoose} onReplay={onReplay} />
      ))}
      <div ref={end} />
    </div>
  )
}
