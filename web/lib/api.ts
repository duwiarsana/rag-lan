export type ApiError = { error?: string; detail?: string } & Record<string, any>

const BASE = process.env.NEXT_PUBLIC_API_BASE_URL || process.env.NEXT_PUBLIC_API_BASE || 'http://127.0.0.1:8000'
const API_KEY = process.env.NEXT_PUBLIC_API_KEY

async function handle<T>(res: Response): Promise<T> {
  const text = await res.text()
  let data: any = null
  try { data = text ? JSON.parse(text) : null } catch { /* ignore */ }
  if (!res.ok) {
    const detail = data?.error || data?.detail || text || 'API request failed'
    throw new Error(detail)
  }
  return (data as T)
}

function headers(extra?: Record<string,string>): HeadersInit {
  const h: Record<string,string> = { 'Content-Type': 'application/json', ...(extra||{}) }
  if (API_KEY) h['Authorization'] = `Bearer ${API_KEY}`
  return h
}

export const api = {
  get: async <T=any>(path: string) => {
    const res = await fetch(`${BASE}${path}`, { method: 'GET', headers: headers() })
    return handle<T>(res)
  },
  post: async <T=any>(path: string, body: any) => {
    const res = await fetch(`${BASE}${path}`, { method: 'POST', headers: headers(), body: JSON.stringify(body) })
    return handle<T>(res)
  },
}
