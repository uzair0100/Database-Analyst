// One question and its answer. The card's look depends on the action.
import { useEffect, useState } from 'react'
import ResultChart from './ResultChart.jsx'
import ResultTable from './ResultTable.jsx'
import SqlBlock from './SqlBlock.jsx'
import Timings from './Timings.jsx'

export default function TurnCard({ turn, sources, busy, latest, onChoose, onReplay }) {
  const { result } = turn
  const action = turn.status === 'failed' ? 'error' : result?.action

  return (
    <article className={`card ${action || 'pending'}`}>
      <Question turn={turn} />
      {result?.follow_up && <p className="follow-up">Follow-up of previous question</p>}
      {turn.status === 'pending' && <Thinking />}
      {turn.status === 'failed' && <p className="answer">{turn.error}</p>}
      {result && (
        <>
          <div className="answer-row">
            <p className="answer">{result.action === 'sql' ? result.summary_text : result.message}</p>
            {result.audio_url && (
              <button onClick={() => onReplay(result.audio_url)} aria-label="Replay the answer">
                ▶ Replay
              </button>
            )}
          </div>
          {result.action === 'refuse' && (
            <p className="muted">Refused by: <strong>{result.refused_by}</strong></p>
          )}
          {result.action === 'clarify' && (
            <div className="options">
              {(result.options || []).map((option) => (
                <button key={option} disabled={busy || !latest} onClick={() => onChoose(option)}>
                  {option}
                </button>
              ))}
            </div>
          )}
          {result.action === 'sql' && (
            <>
              <ResultChart result={result} />
              {result.chart_type !== 'number' && <ResultTable result={result} />}
            </>
          )}
          {result.model && (
            <p className="model">
              {result.cached ? 'Saved answer from' : 'Answered by'} {result.model}
            </p>
          )}
          <SqlBlock result={result} sources={sources} />
          <Timings timings={result.timings} />
        </>
      )}
    </article>
  )
}

function Question({ turn }) {
  const { result } = turn
  if (turn.kind === 'choice') return <p className="question">You chose: {turn.text}</p>
  if (turn.kind === 'text') return <p className="question">You typed: {turn.text}</p>
  if (!result) return <p className="question">Your spoken question</p>
  const changed = result.corrected_text && result.corrected_text !== result.transcript
  return (
    <div className="question">
      <p>Heard: {result.transcript || '(nothing)'}</p>
      {changed && <p className="corrected">Corrected: {result.corrected_text}</p>}
      {result.corrections?.map((c, i) => (
        <span className="chip" key={i} title={`score ${c.score}`}>{c.heard} → {c.corrected}</span>
      ))}
    </div>
  )
}

// shown only if the answer takes longer than 300 ms, so quick answers do not flash
function Thinking() {
  const [stage, setStage] = useState(0)
  useEffect(() => {
    const timers = [setTimeout(() => setStage(1), 300), setTimeout(() => setStage(2), 10000)]
    return () => timers.forEach(clearTimeout)
  }, [])
  if (stage === 0) return null
  return (
    <p className="muted" role="status">
      <span className="spinner" /> {stage === 1 ? 'Thinking…' : 'Still working. This is slower than usual…'}
    </p>
  )
}
