'use client'
import { useState } from 'react'
import { api } from '../../lib/api'

type Hit = { doc_id: string; uri: string; score: number; snippet: string }

type QueryResponse = { answer: string; sources: Hit[] } | { error: string }

export default function ChatPage() {
  const [query, setQuery] = useState('')
  const [loading, setLoading] = useState(false)
  const [resp, setResp] = useState<QueryResponse | null>(null)
  const [error, setError] = useState<string | null>(null)

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    setError(null)
    setResp(null)
    try {
      const data = await api.post<QueryResponse>('/query', { query, top_k: 5 })
      setResp(data)
    } catch (err: any) {
      const msg = err?.message || 'API request failed'
      setError(msg)
      if (typeof window !== 'undefined') window.alert(`API request failed: ${msg}`)
    } finally {
      setLoading(false)
    }
  }

  const sources = (resp && 'sources' in resp) ? (resp as any).sources as Hit[] : []
  const answer = (resp && 'answer' in resp) ? (resp as any).answer as string : ''

  return (
    <div>
      <h1>RAG Chat</h1>
      <form onSubmit={onSubmit}>
        <textarea
          rows={5}
          style={{ width: '100%', padding: 8 }}
          placeholder="Tulis pertanyaan..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <div style={{ marginTop: 8 }}>
          <button type="submit" disabled={loading || !query.trim()}>
            {loading ? 'Mengirim...' : 'Kirim'}
          </button>
        </div>
      </form>

      {error && <p style={{ color: 'red', marginTop: 12 }}>Error: {error}</p>}

      {resp && 'answer' in resp && (
        <div style={{ marginTop: 24 }}>
          <h2>Jawaban</h2>
          <p style={{ whiteSpace: 'pre-wrap' }}>{answer || '(kosong)'}</p>

          <h3 style={{ marginTop: 16 }}>Sumber</h3>
          <ul>
            {sources.map((h, i) => (
              <li key={i} style={{ marginBottom: 12 }}>
                <div><strong>URI:</strong> {h.uri}</div>
                <div><strong>Score:</strong> {h.score.toFixed(4)}</div>
                <div><strong>Snippet:</strong> <span style={{ whiteSpace: 'pre-wrap' }}>{h.snippet}</span></div>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
