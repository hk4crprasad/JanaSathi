import { useEffect, useRef, useState } from 'react'
import { ApiError, createSession, getConfig, getSession, sendTurn } from './api'
import type { Complaint, Config, SessionInfo, Slots, TurnInput, TurnResponse } from './api'
import ComplaintCards from './components/ComplaintCards'
import DemoBanner from './components/DemoBanner'
import MicButton from './components/MicButton'
import type { MicState } from './components/MicButton'
import SampleButtons from './components/SampleButtons'
import SlotChips from './components/SlotChips'
import StepDots from './components/StepDots'
import Transcript from './components/Transcript'
import type { Line } from './components/Transcript'
import TypingBox from './components/TypingBox'
import { speak, stopSpeaking } from './speak'
import { STR, toLang } from './strings'
import { useRecorder } from './useRecorder'
import { useStreamingVoice } from './useStreamingVoice'

const SESSION_KEY = 'janasathi_session_id'
const WELCOME = 'Namaskar! I can help report a problem like water, roads or lights. Odia, Hindi or English?'
const NETWORK_ERROR = 'Cannot reach the server. Please check your network.'

const ERROR_TEXT: Record<string, string> = {
  NO_SPEECH: "I didn't hear anything, please speak again.",
  STT_BAD_AUDIO: "I couldn't use that recording. Please speak again or type.",
  STT_AUTH: 'Speech service key problem — please type.',
  STT_BUSY: 'Service busy, please try again.',
  STT_ERROR: 'Speech service problem — please type.',
  LLM_INVALID: "I didn't understand that. Please say it again.",
}
const STT_FAILED = ['STT_AUTH', 'STT_ERROR'] // these open the typing box
const VOICE_ERROR: Record<string, string> = { MIC_BLOCKED: 'Microphone blocked — use the typing box', NETWORK: NETWORK_ERROR }

interface View {
  state: string
  step: number
  language: string | null
  slots: Slots
  reply: string
  showTyping: boolean
  complaint: Complaint | null
}

const INITIAL: View = { state: 'WELCOME', step: 0, language: null, slots: {}, reply: WELCOME, showTyping: false, complaint: null }

const fromSession = (s: SessionInfo): View => ({
  state: s.state,
  step: s.step,
  language: s.language,
  slots: s.slots,
  reply: s.reply_text || WELCOME,
  showTyping: !!s.show_typing,
  complaint: s.complaint ?? null,
})

function storedSessionId(): string | null {
  try {
    return localStorage.getItem(SESSION_KEY)
  } catch {
    return null
  }
}

// Rate-limit hits keep the session; anything else is treated as a network problem.
const failure = (e: unknown, language: string | null) =>
  e instanceof ApiError && e.code === 'RATE_LIMITED' ? STR.rateLimited[toLang(language)] : NETWORK_ERROR

async function newSession() {
  const created = await createSession()
  try {
    localStorage.setItem(SESSION_KEY, created.session_id)
  } catch {
    // private mode: session just won't survive a reload
  }
  return created
}

async function loadSession() {
  const id = storedSessionId()
  if (id) {
    try {
      return await getSession(id)
    } catch (e) {
      if (!(e instanceof ApiError && e.status === 404)) throw e
    }
  }
  return newSession()
}

export default function App() {
  const [config, setConfig] = useState<Config | null>(null)
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [view, setView] = useState<View>(INITIAL)
  const [lines, setLines] = useState<Line[]>([])
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [speaking, setSpeaking] = useState(false)
  const [handsFree, setHandsFree] = useState(true)
  const playId = useRef(0) // lets a stale playback ignore its own end
  const lastAudio = useRef<string | null>(null)
  const spoken = useRef(false) // has any reply been spoken yet? (the first tap speaks the greeting)

  const recorder = useRecorder((r) => send('blob' in r ? { audio: r.blob } : { silence: true }))
  // Live streaming over /ws/voice; when it is unavailable the REST recorder above is used instead.
  const voice = useStreamingVoice({
    sessionId,
    language: view.language,
    autoListen: handsFree,
    expectAudio: config?.tts !== 'mock', // unknown yet -> assume server audio and wait briefly for it
    onTurn: applyTurn,
    onSessionLost: () => void sessionLost(),
  })

  function play(text: string, audio: string | null, language: string | null) {
    voice.cancel() // never talk over the live mic or a streamed reply
    spoken.current = true
    const id = ++playId.current
    setSpeaking(true)
    void speak(text, audio, language).then(() => id === playId.current && setSpeaking(false))
  }

  function stopPlayback() {
    playId.current++
    stopSpeaking()
    voice.interrupt()
    setSpeaking(false)
  }

  useEffect(() => {
    let cancelled = false
    getConfig()
      .then((c) => !cancelled && setConfig(c))
      .catch((e) => !cancelled && setError(failure(e, null)))
    loadSession()
      .then((s) => {
        if (cancelled) return
        setSessionId(s.session_id)
        setView(fromSession(s))
      })
      .catch((e) => !cancelled && setError(failure(e, null)))
    return () => {
      cancelled = true
      stopSpeaking()
    }
  }, [])

  async function startOver() {
    stopPlayback()
    recorder.cancel()
    voice.cancel()
    spoken.current = false
    setError(null)
    setLines([])
    lastAudio.current = null
    try {
      const s = await newSession()
      setSessionId(s.session_id)
      setView(fromSession(s))
    } catch (e) {
      setError(failure(e, view.language))
    }
  }

  async function sessionLost() {
    await startOver()
    setError('Your session expired, so I started a new one.')
  }

  // Shows a turn (from REST or the voice socket); speaking it is up to the caller.
  function applyTurn(r: TurnResponse) {
    spoken.current = true
    lastAudio.current = r.reply_audio
    setView((v) => ({
      state: r.state,
      step: r.step,
      language: r.language ?? v.language,
      slots: r.slots,
      reply: r.reply_text,
      showTyping: r.show_typing || STT_FAILED.includes(r.error_code ?? ''),
      complaint: r.complaint ?? v.complaint,
    }))
    setLines((l) => [...l, { you: r.transcript, bot: r.reply_text }])
    setError(r.error_code ? (ERROR_TEXT[r.error_code] ?? 'Something went wrong. Please try again.') : null)
  }

  async function send(input: TurnInput) {
    if (!sessionId || busy) return
    stopPlayback()
    voice.cancel()
    setBusy(true)
    setError(null)
    try {
      const r = await sendTurn(sessionId, input)
      applyTurn(r)
      play(r.reply_text, r.reply_audio, r.language ?? view.language)
    } catch (e) {
      if (e instanceof ApiError && e.status === 404) {
        await sessionLost()
      } else {
        setError(failure(e, view.language))
      }
    } finally {
      setBusy(false)
    }
  }

  const ended = view.state === 'FINAL' || view.state === 'CANCELLED'
  const micState: MicState =
    voice.state !== 'idle' ? voice.state : busy ? 'thinking' : recorder.recording ? 'listening' : speaking ? 'speaking' : 'idle'
  const voiceError = voice.errorCode
    ? voice.errorCode === 'RATE_LIMITED'
      ? STR.rateLimited[toLang(view.language)]
      : (ERROR_TEXT[voice.errorCode] ?? VOICE_ERROR[voice.errorCode] ?? 'Something went wrong. Please try again.')
    : null
  const message = recorder.error ?? voiceError ?? error
  const typingNeeded = view.showTyping || !!recorder.error || ['MIC_BLOCKED', ...STT_FAILED].includes(voice.errorCode ?? '')
  const listening = recorder.recording || voice.state === 'listening'

  function micStart() {
    stopPlayback()
    if (!voice.available) return void recorder.start()
    voice.unlock() // create/resume the AudioContext inside the tap
    if (!spoken.current) {
      spoken.current = true // first tap: speak the welcome, then the mic opens by itself
      voice.greet(view.reply, view.language)
      return
    }
    void voice.start().then((handled) => {
      if (!handled) void recorder.start() // socket/worklet unavailable: REST recorder for this tap
    })
  }

  return (
    <div className="mx-auto flex min-h-screen max-w-md flex-col items-center gap-5 pb-8" data-session={sessionId ?? ''}>
      <header className="flex w-full items-center justify-between gap-2 bg-green-800 px-4 py-3 text-white">
        <div>
          <h1 className="text-2xl font-bold">JanaSathi AI</h1>
          <p className="text-base">Your Voice, Your Rights</p>
        </div>
        <button type="button" onClick={startOver} className="min-h-14 rounded-xl border-2 border-white px-3 text-base font-semibold">
          Start over
        </button>
      </header>

      <DemoBanner config={config} />
      <StepDots step={view.step} />

      <main className="flex w-full flex-1 flex-col items-center gap-6 px-4">
        <div className="w-full rounded-2xl border-2 border-stone-300 bg-white p-4">
          <p lang={view.language ?? 'en'} className="text-2xl leading-snug" aria-live="polite">
            {view.reply}
          </p>
          <button
            type="button"
            onClick={() => play(view.reply, lastAudio.current, view.language)}
            className="mt-3 min-h-14 rounded-xl border-2 border-green-800 px-4 text-lg font-semibold text-green-900"
          >
            ▶ Listen again
          </button>
        </div>

        <SlotChips slots={view.slots} />

        {message && (
          <p role="alert" className="w-full rounded-xl bg-red-100 p-3 text-lg font-semibold text-red-900">
            {message}
          </p>
        )}

        {ended ? (
          <>
            {view.state === 'FINAL' && view.complaint && <ComplaintCards complaint={view.complaint} language={view.language} />}
            <button
              type="button"
              onClick={startOver}
              className="min-h-14 w-full rounded-xl bg-green-800 px-4 py-3 text-2xl font-bold text-white"
            >
              Start over
            </button>
          </>
        ) : (
          <>
            <MicButton
              state={micState}
              level={recorder.recording ? recorder.level : voice.level}
              disabled={!sessionId}
              onStart={micStart}
              onStop={() => {
                voice.stop()
                recorder.stop()
              }}
              onInterrupt={voice.available ? micStart : stopPlayback}
            />
            {voice.partialText && (voice.state === 'listening' || voice.state === 'thinking') && (
              <p lang={view.language ?? undefined} className="w-full rounded-xl bg-stone-100 p-3 text-2xl leading-snug">
                {voice.partialText}
              </p>
            )}
            {voice.available && (
              <label className="flex min-h-14 w-full items-center gap-3 text-lg font-semibold">
                <input
                  type="checkbox"
                  checked={handsFree}
                  onChange={(e) => setHandsFree(e.target.checked)}
                  className="h-7 w-7 accent-green-800"
                />
                Hands-free (mic opens by itself)
              </label>
            )}
            {typingNeeded && <TypingBox disabled={busy || listening} onSend={(text) => send({ text })} />}
            <SampleButtons demo={!!config?.demo_mode} disabled={busy || listening || !sessionId} onSample={(sample) => send({ sample })} />
          </>
        )}

        <Transcript lines={lines} />
      </main>
    </div>
  )
}
