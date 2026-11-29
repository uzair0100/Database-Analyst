// All calls to the backend, with one place for timeouts and error messages.
export const API = 'http://localhost:8000'

const DOWN = 'Cannot reach the backend. Check that it is running on port 8000.'

async function request(path, options = {}, timeout = 90000) {
  let response
  try {
    response = await fetch(API + path, { ...options, signal: AbortSignal.timeout(timeout) })
  } catch (problem) {
    throw new Error(problem.name === 'TimeoutError' ? 'The backend took too long to answer.' : DOWN)
  }
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = data?.detail
    throw new Error(typeof detail === 'string' ? detail : `The backend returned error ${response.status}.`)
  }
  return data
}

const json = (body) => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
})

function form(fields) {
  const data = new FormData()
  for (const [name, ...value] of fields) data.append(name, ...value)
  return { method: 'POST', body: data }
}

export const getHealth = () => request('/health', {}, 3000)
export const getSources = () => request('/sources', {}, 10000)
export const addSource = (connString) => request('/sources', json({ conn_string: connString }), 180000)
export const uploadSource = (file) => request('/sources/upload', form([['file', file]]), 180000)
export const askText = (question, sessionId) =>
  request('/ask_text', json({ question, session_id: sessionId }))
export const askVoice = (audio, sessionId) =>
  request('/ask_voice', form([['audio', audio, 'question.webm'], ['session_id', sessionId]]))
