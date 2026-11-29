// The single page: holds the conversation and connects the microphone, player and backend.
import { useCallback, useEffect, useRef, useState } from 'react'
import { askText, askVoice, getSources } from './api.js'
import Conversation from './components/Conversation.jsx'
import Header from './components/Header.jsx'
import InputBar from './components/InputBar.jsx'
import SourcesPanel from './components/SourcesPanel.jsx'
import useHealth from './hooks/useHealth.js'
import usePlayer from './hooks/usePlayer.js'
import useRecorder from './hooks/useRecorder.js'

export default function App() {
  const [turns, setTurns] = useState([])
  const [busy, setBusy] = useState(false)
  const [muted, setMuted] = useState(false)
  const [listening, setListening] = useState(false) // started by itself after a question
  const [micError, setMicError] = useState('')
  const [sources, setSources] = useState([])
  const [sourcesError, setSourcesError] = useState('')
  const [sessionId, setSessionId] = useState(() => crypto.randomUUID())
  const health = useHealth()
  const player = usePlayer()

  // refs: values that callbacks need to read at the moment they run, not when created
  const session = useRef(sessionId)
  const working = useRef(false)
  const mutedNow = useRef(muted)
  const recorderRef = useRef(null)

  const recorder = useRecorder((audio) => ask({ kind: 'voice', audio }), setMicError)
  useEffect(() => {
    recorderRef.current = recorder
    mutedNow.current = muted
  })

  const loadSources = useCallback(() => {
    getSources().then(
      (list) => {
        setSources(list)
        setSourcesError('')
      },
      (problem) => setSourcesError(problem.message),
    )
  }, [])

  // load the list at the start, and again when the backend comes back
  useEffect(() => {
    if (health !== 'down') loadSources()
  }, [health, loadSources])

  function startRecording(automatic = false) {
    if (working.current) return
    player.stop()
    setMicError('')
    setListening(automatic)
    recorderRef.current.start()
  }

  async function ask({ kind, audio, text }) {
    if (working.current) return
    working.current = true
    setBusy(true)
    setListening(false)
    player.stop()
    const mySession = session.current
    const id = crypto.randomUUID()
    const update = (changes) =>
      setTurns((all) => all.map((turn) => (turn.id === id ? { ...turn, ...changes } : turn)))
    setTurns((all) => [...all, { id, kind, text, status: 'pending' }])
    try {
      const result = await (kind === 'voice' ? askVoice(audio, mySession) : askText(text, mySession))
      if (session.current !== mySession) return // "New conversation" was pressed
      update({ status: 'done', result })
      working.current = false
      if (result.audio_url && !mutedNow.current) {
        const listenNext = () => {
          if (session.current === mySession) startRecording(true)
        }
        player.play(result.audio_url, result.action === 'clarify' ? listenNext : undefined)
      }
    } catch (problem) {
      if (session.current !== mySession) return
      update({ status: 'failed', error: problem.message })
    } finally {
      if (session.current === mySession) {
        working.current = false
        setBusy(false)
      }
    }
  }

  function newConversation() {
    const next = crypto.randomUUID()
    session.current = next
    working.current = false
    recorder.cancel()
    player.stop()
    setSessionId(next)
    setTurns([])
    setBusy(false)
    setListening(false)
  }

  function toggleMute() {
    if (!muted) player.stop()
    setMuted(!muted)
  }

  let mode = 'idle'
  if (player.speaking) mode = 'speaking'
  if (recorder.state !== 'idle') mode = recorder.state
  if (busy) mode = 'thinking'

  return (
    <div className="app">
      <Header health={health} muted={muted} onToggleMute={toggleMute} onNew={newConversation} />
      <div className="body">
        <SourcesPanel sources={sources} error={sourcesError} onAdded={loadSources} />
        <main>
          {health === 'down' && (
            <p className="banner" role="alert">
              The backend is not reachable. Start it on port 8000; this page reconnects by itself.
            </p>
          )}
          {micError && <p className="banner" role="alert">{micError}</p>}
          <Conversation
            turns={turns}
            sources={sources}
            busy={busy}
            onChoose={(text) => ask({ kind: 'choice', text })}
            onReplay={(url) => player.play(url)}
          />
          <InputBar
            mode={mode}
            seconds={recorder.seconds}
            listening={listening}
            onStart={() => startRecording()}
            onStop={recorder.stop}
            onCancel={() => {
              recorder.cancel()
              player.stop()
              setListening(false)
            }}
            onSend={(text) => ask({ kind: 'text', text })}
          />
        </main>
      </div>
    </div>
  )
}
