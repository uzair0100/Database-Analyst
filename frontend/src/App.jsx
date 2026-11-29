// The only page for now: shows whether the backend answers, to prove the two are connected.
import { useEffect, useState } from 'react'

const HEALTH_URL = 'http://localhost:8000/health'

export default function App() {
  const [result, setResult] = useState('checking...')

  // runs once when the page opens
  useEffect(() => {
    fetch(HEALTH_URL)
      .then((response) => response.json())
      .then((data) => setResult(JSON.stringify(data)))
      .catch((error) => setResult(`backend not reachable (${error.message})`))
  }, [])

  return (
    <main>
      <h1>Voice Data Analyst</h1>
      <p>Backend health: {result}</p>
    </main>
  )
}
