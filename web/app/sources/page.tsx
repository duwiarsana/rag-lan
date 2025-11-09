'use client'
import { useEffect, useState } from 'react'
import { api } from '../../lib/api'

type Stats = { documents: number; chunks: number }

export default function SourcesPage() {
  const [stats, setStats] = useState<Stats | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const run = async () => {
      try {
        const data = await api.get<Stats>('/stats')
        setStats(data)
      } catch (e: any) {
        const msg = e?.message || 'API request failed'
        setError(msg)
        if (typeof window !== 'undefined') window.alert(`API request failed: ${msg}`)
      }
    }
    run()
  }, [])

  return (
    <div>
      <h1>Sumber & Statistik</h1>
      {error && <p style={{ color: 'red' }}>Error: {error}</p>}
      {!error && !stats && <p>Loading...</p>}
      {stats && (
        <div style={{ lineHeight: 1.8 }}>
          <div><strong>Total Documents:</strong> {stats.documents}</div>
          <div><strong>Total Chunks:</strong> {stats.chunks}</div>
        </div>
      )}
    </div>
  )
}
