// How long each stage took, in seconds.
const STAGES = ['stt', 'correct', 'pick', 'llm', 'execute', 'summary', 'tts', 'total']

export default function Timings({ timings }) {
  return (
    <dl className="timings" aria-label="Time per stage in seconds">
      {STAGES.filter((stage) => stage in timings).map((stage) => (
        <div key={stage}>
          <dt>{stage}</dt>
          <dd>{timings[stage].toFixed(2)}s</dd>
        </div>
      ))}
    </dl>
  )
}
