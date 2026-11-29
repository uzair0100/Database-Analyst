// Plays one answer at a time and tells whether it is speaking.
import { useCallback, useEffect, useRef, useState } from 'react'
import { API } from '../api.js'

export default function usePlayer() {
  const [speaking, setSpeaking] = useState(false)
  const audio = useRef(null)

  const stop = useCallback(() => {
    if (audio.current) {
      audio.current.onended = null
      audio.current.pause()
      audio.current = null
    }
    setSpeaking(false)
  }, [])

  const play = useCallback((url, onEnded) => {
    stop()
    const clip = new Audio(API + url)
    audio.current = clip
    clip.onended = () => {
      setSpeaking(false)
      onEnded?.()
    }
    setSpeaking(true)
    // fails if the browser blocks autoplay or the clip is gone: the replay button stays
    clip.play().catch(() => {
      if (audio.current === clip) setSpeaking(false)
    })
  }, [stop])

  useEffect(() => stop, [stop])

  return { speaking, play, stop }
}
