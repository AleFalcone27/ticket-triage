import { useEffect, useRef, useState, type FormEvent } from 'react'
import './App.css'

type Health = {
  api: string
  database: string
  pgvector?: string | null
  detail?: string
}

type Message = {
  role: 'user' | 'assistant'
  text: string
  sources?: string[]
}

type ChatResponse = {
  answer: string
  sources: string[]
}

function App() {
  const [health, setHealth] = useState<Health | null>(null)
  const [healthError, setHealthError] = useState(false)
  const [messages, setMessages] = useState<Message[]>([])
  const [question, setQuestion] = useState('')
  const [loading, setLoading] = useState(false)
  const bottomRef = useRef<HTMLDivElement>(null)

  // On load, ask the API whether it can reach the database.
  useEffect(() => {
    fetch('/api/health')
      .then((res) => res.json())
      .then(setHealth)
      .catch(() => setHealthError(true))
  }, [])

  // Keep the latest message in view.
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  // Send the question to the backend and add the reply to the conversation.
  async function send(event: FormEvent) {
    event.preventDefault()
    const text = question.trim()
    if (!text || loading) return

    setMessages((prev) => [...prev, { role: 'user', text }])
    setQuestion('')
    setLoading(true)

    try {
      const res = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: text }),
      })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const data: ChatResponse = await res.json()
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: data.answer, sources: data.sources },
      ])
    } catch {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: 'Could not reach the backend.' },
      ])
    } finally {
      setLoading(false)
    }
  }

  const dbOk = health?.database === 'ok'

  return (
    <main className="app">
      <header className="header">
        <h1>Ticket Triage</h1>
        <p className={`status ${dbOk ? 'ok' : 'error'}`}>
          {healthError
            ? 'API unreachable'
            : !health
              ? 'Checking…'
              : dbOk
                ? `API and database connected · pgvector ${health.pgvector ?? '—'}`
                : `Database unreachable${health.detail ? `: ${health.detail}` : ''}`}
        </p>
      </header>

      <section className="messages" aria-live="polite">
        {messages.length === 0 && (
          <p className="empty">Type a question to get started.</p>
        )}
        {messages.map((message, index) => (
          <article key={index} className={`message ${message.role}`}>
            <p>{message.text}</p>
            {message.sources && message.sources.length > 0 && (
              <ul className="sources">
                {message.sources.map((source) => (
                  <li key={source}>{source}</li>
                ))}
              </ul>
            )}
          </article>
        ))}
        {loading && <p className="empty">Thinking…</p>}
        <div ref={bottomRef} />
      </section>

      <form className="composer" onSubmit={send}>
        <input
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder="Ask a question…"
          aria-label="Question"
        />
        <button type="submit" disabled={loading || !question.trim()}>
          Send
        </button>
      </form>
    </main>
  )
}

export default App
