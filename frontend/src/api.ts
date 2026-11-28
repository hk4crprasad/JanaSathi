export type Provider = 'sarvam' | 'wispr' | 'mock' | 'rule-based'

export interface Config {
  demo_mode: boolean
  stt: Provider
  tts: Provider
  llm: Provider
}

export interface SlotValue {
  value: string
  confidence: number
  confirmed?: boolean
}
export type Slots = Record<string, SlotValue>

export interface SessionInfo {
  session_id: string
  state: string
  language: string | null
  slots: Slots
  attempts: Record<string, number>
  step: number // 0..4, -1 = cancelled
  needs_confirmation?: string[]
  show_typing?: boolean
  reply_text?: string
  complaint?: Complaint // present when the state is FINAL
}

// A verified place to submit; only routes with a source_url are ever returned.
export interface Route {
  id: string
  name: string
  name_or: string
  url: string
  how: string
  how_or: string
  categories: string[]
  source_url: string
  checked: string
}

export interface Complaint {
  id: string
  text_en: string
  text_or: string
  pdf_url: string
  routes: Route[]
}

export interface TurnResponse {
  transcript: string
  reply_text: string
  reply_audio: string | null // data URL; null -> use browser speechSynthesis
  state: string
  language: string | null
  slots: Slots
  needs_confirmation: string[]
  error_code: string | null
  show_typing: boolean
  step: number
  complaint?: Complaint // present once the state is FINAL
}

export type TurnInput =
  | { text: string }
  | { audio: Blob }
  | { silence: true }
  | { sample: 'or' | 'hinglish' } // backend swaps in the next scripted demo line

export class ApiError extends Error {
  status: number
  code: string | null // e.g. RATE_LIMITED
  constructor(status: number, message: string, code: string | null = null) {
    super(message)
    this.status = status
    this.code = code
  }
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init)
  if (!res.ok) {
    const body = (await res.json().catch(() => null)) as { error_code?: string } | null
    throw new ApiError(res.status, `${init?.method ?? 'GET'} ${url} failed: ${res.status}`, body?.error_code ?? null)
  }
  return res.json() as Promise<T>
}

export const getConfig = () => request<Config>('/api/config')

export const createSession = () => request<SessionInfo>('/api/session', { method: 'POST' })

export const getSession = (id: string) => request<SessionInfo>(`/api/session/${encodeURIComponent(id)}`)

export function sendTurn(sessionId: string, input: TurnInput) {
  const form = new FormData()
  form.append('session_id', sessionId)
  if ('text' in input) form.append('text', input.text)
  else if ('audio' in input) form.append('audio', input.audio, input.audio.type.includes('mp4') ? 'speech.mp4' : 'speech.webm') // iOS records mp4
  else if ('silence' in input) form.append('silence', 'true')
  else form.append('sample', input.sample)
  return request<TurnResponse>('/api/turn', { method: 'POST', body: form })
}
