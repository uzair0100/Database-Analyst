// The microphone: start, stop (send) and cancel (throw away), with a timer.
import { useCallback, useEffect, useRef, useState } from 'react'

const MAX_SECONDS = 30

function explain(problem) {
  if (problem.name === 'NotAllowedError') {
    return 'Microphone access is blocked. Click the icon at the left of the address bar, set ' +
      'Microphone to Allow, then reload the page.'
  }
  if (problem.name === 'NotFoundError') return 'No microphone was found. Plug one in and try again.'
  return `Cannot use the microphone: ${problem.message}`
}

export default function useRecorder(onAudio, onError) {
  const [state, setState] = useState('idle') // idle, starting or recording
  const [seconds, setSeconds] = useState(0)
  const take = useRef(null) // the current recording: { recorder, cancelled }
  const handlers = useRef({ onAudio, onError })
  useEffect(() => {
    handlers.current = { onAudio, onError }
  })

  const finish = useCallback((cancelled) => {
    const current = take.current
    if (!current) return
    current.cancelled = current.cancelled || cancelled
    take.current = null
    setState('idle')
    if (current.recorder) current.recorder.stop()
    else current.cancelled = true // released before the microphone was ready
  }, [])

  const stop = useCallback(() => finish(false), [finish])
  const cancel = useCallback(() => finish(true), [finish])

  const start = useCallback(async () => {
    if (take.current) return
    const current = { recorder: null, cancelled: false }
    take.current = current
    setState('starting')
    setSeconds(0)
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const release = () => stream.getTracks().forEach((track) => track.stop())
      if (current.cancelled) return release()
      const chunks = []
      current.recorder = new MediaRecorder(stream)
      current.recorder.ondataavailable = (event) => chunks.push(event.data)
      current.recorder.onstop = () => {
        release() // turns the microphone light off
        const audio = new Blob(chunks, { type: current.recorder.mimeType })
        if (!current.cancelled && audio.size > 0) handlers.current.onAudio(audio)
      }
      current.recorder.start()
      setState('recording')
    } catch (problem) {
      take.current = null
      setState('idle')
      handlers.current.onError(explain(problem))
    }
  }, [])

  useEffect(() => {
    if (state !== 'recording') return undefined
    const began = Date.now()
    const timer = setInterval(() => {
      const passed = Math.floor((Date.now() - began) / 1000)
      setSeconds(passed)
      if (passed >= MAX_SECONDS) stop()
    }, 250)
    return () => clearInterval(timer)
  }, [state, stop])

  useEffect(() => cancel, [cancel]) // leaving the page turns the microphone off

  return { state, seconds, start, stop, cancel }
}
