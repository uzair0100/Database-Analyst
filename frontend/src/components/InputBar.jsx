// Bottom bar: the microphone (hold or click, or hold Space) and a text box.
import { useEffect, useRef, useState } from 'react'

const HOLD_MS = 400 // a longer press means "hold to talk", a shorter one is a click
const LABELS = {
  idle: 'Hold or click to speak',
  starting: 'Starting the microphone…',
  recording: 'Recording',
  thinking: 'Thinking…',
  speaking: 'Speaking… press to interrupt',
}

export default function InputBar({ mode, seconds, listening, onStart, onStop, onCancel, onSend }) {
  const [text, setText] = useState('')
  const pressedAt = useRef(null)
  const spaceAt = useRef(null)
  const thinking = mode === 'thinking'
  const active = mode === 'recording' || mode === 'starting'

  // keep the latest values for the keyboard listeners, which are added only once
  const now = useRef({})
  useEffect(() => {
    now.current = { thinking, active, onStart, onStop, onCancel }
  })

  useEffect(() => {
    const typing = (target) => target.closest?.('input, textarea, select')
    function down(event) {
      const { thinking, active, onStart, onStop, onCancel } = now.current
      if (event.key === 'Escape') return onCancel()
      if (event.code !== 'Space' || typing(event.target)) return
      event.preventDefault() // no page scroll, no button click
      if (event.repeat || thinking) return
      if (active) return onStop()
      spaceAt.current = Date.now()
      onStart()
    }
    function up(event) {
      if (event.code !== 'Space' || spaceAt.current === null) return
      event.preventDefault()
      const held = Date.now() - spaceAt.current
      spaceAt.current = null
      if (held >= HOLD_MS) now.current.onStop()
      else now.current.onCancel() // a tap is too short to be a question
    }
    window.addEventListener('keydown', down)
    window.addEventListener('keyup', up)
    return () => {
      window.removeEventListener('keydown', down)
      window.removeEventListener('keyup', up)
    }
  }, [])

  function pointerDown(event) {
    if (event.button !== 0) return
    if (active) return onStop() // second click of click-to-toggle
    event.currentTarget.setPointerCapture(event.pointerId)
    pressedAt.current = Date.now()
    onStart()
  }

  function pointerUp() {
    if (pressedAt.current && Date.now() - pressedAt.current >= HOLD_MS) onStop()
    pressedAt.current = null
  }

  function submit(event) {
    event.preventDefault()
    if (!text.trim() || thinking) return
    onSend(text.trim())
    setText('')
  }

  return (
    <div className="input-bar">
      <button
        className={`mic ${mode}`}
        disabled={thinking}
        aria-label={active ? 'Stop and send' : 'Speak a question'}
        onPointerDown={pointerDown}
        onPointerUp={pointerUp}
        onPointerCancel={pointerUp}
        onClick={(event) => event.detail === 0 && (active ? onStop() : onStart())} // Enter key
        onContextMenu={(event) => event.preventDefault()}
      >
        {active ? '■' : '🎤'}
      </button>
      <div className="mic-label" role="status">
        {listening && active ? <strong>Listening… answer, then click ■</strong> : LABELS[mode]}
        {mode === 'recording' && <span> {seconds}s · Esc cancels</span>}
      </div>
      <form onSubmit={submit}>
        <input type="text" value={text} disabled={thinking} aria-label="Type a question"
          placeholder="…or type a question" onChange={(event) => setText(event.target.value)} />
        <button type="submit" disabled={thinking || !text.trim()}>Send</button>
      </form>
    </div>
  )
}
