// Asks the backend every few seconds whether it is alive.
import { useEffect, useState } from 'react'
import { getHealth } from '../api.js'

export default function useHealth() {
  const [health, setHealth] = useState('checking') // checking, ok or down

  useEffect(() => {
    const check = () => getHealth().then(() => setHealth('ok'), () => setHealth('down'))
    check()
    const timer = setInterval(check, 5000)
    return () => clearInterval(timer)
  }, [])

  return health
}
