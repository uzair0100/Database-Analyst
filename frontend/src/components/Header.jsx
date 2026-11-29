// Top bar: name, backend status dot, mute and "New conversation".
const STATUS = { ok: 'Backend connected', down: 'Backend not reachable', checking: 'Checking…' }

export default function Header({ health, muted, onToggleMute, onNew }) {
  return (
    <header>
      <h1>Voice Data Analyst</h1>
      <span className="status">
        <span className={`dot ${health}`} aria-hidden="true" />
        {STATUS[health]}
      </span>
      <span className="spacer" />
      <button onClick={onToggleMute} aria-pressed={muted}>
        {muted ? '🔇 Sound off' : '🔊 Sound on'}
      </button>
      <button onClick={onNew}>New conversation</button>
    </header>
  )
}
