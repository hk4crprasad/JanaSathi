import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError, createSession, getConfig, getSession, sendTurn } from './api'
import type { Complaint, Config, SessionInfo, Slots, TurnInput, TurnResponse } from './api'
import { ComplaintActions, ComplaintLetters } from './components/ComplaintCards'
import DemoBanner from './components/DemoBanner'
import LanguageBar from './components/LanguageBar'
import MicButton from './components/MicButton'
import type { MicState } from './components/MicButton'
import SampleButtons from './components/SampleButtons'
import SlotChips from './components/SlotChips'
import StepDots from './components/StepDots'
import Spinner from './components/Spinner'
import Toast from './components/Toast'
import Transcript from './components/Transcript'
import type { Line } from './components/Transcript'
import TypingBox from './components/TypingBox'
import { speak, stopSpeaking } from './speak'
import { errorText, STR, toLang } from './strings'
import { useRecorder } from './useRecorder'
import { useStreamingVoice } from './useStreamingVoice'

const SESSION_KEY = 'janasathi_session_id'
const WELCOME = 'Namaskar! I can help report a problem like water, roads or lights. Odia, Hindi or English?'
const STT_FAILED = ['STT_AUTH', 'STT_ERROR'] // these open the typing box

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

// Toast code for a failed request or dropped socket: rate-limit hits keep the session; anything else is "offline" or "server".
const netCode = () => (navigator.onLine ? 'SERVER' : 'OFFLINE')
const failure = (e: unknown) => (e instanceof ApiError && e.code === 'RATE_LIMITED' ? 'RATE_LIMITED' : netCode())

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
  const [notice, setNotice] = useState<{ code: string; n: number } | null>(null) // n restarts the toast timer on repeats
  const [attempt, setAttempt] = useState(0) // bumped by "Try again" after the first load failed
  const [loadFailed, setLoadFailed] = useState(false)
  const [busy, setBusy] = useState(false)
  const [speaking, setSpeaking] = useState(false)
  const [handsFree, setHandsFree] = useState(true)
  const playId = useRef(0) // lets a stale playback ignore its own end
  const lastAudio = useRef<string | null>(null)
  const spoken = useRef(false) // has any reply been spoken yet? (the first tap speaks the greeting)

  const notify = useCallback((code: string | null) => setNotice((cur) => (code ? { code, n: (cur?.n ?? 0) + 1 } : null)), [])
  const dismiss = useCallback(() => setNotice(null), [])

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
    setLoadFailed(false)
    getConfig()
      .then((c) => !cancelled && setConfig(c))
      .catch((e) => !cancelled && notify(failure(e)))
    loadSession()
      .then((s) => {
        if (cancelled) return
        setSessionId(s.session_id)
        setView(fromSession(s))
      })
      .catch((e) => {
        if (cancelled) return
        setLoadFailed(true)
        notify(failure(e))
      })
    return () => {
      cancelled = true
      stopSpeaking()
    }
  }, [attempt, notify])

  useEffect(() => {
    const off = () => notify('OFFLINE')
    window.addEventListener('offline', off)
    return () => window.removeEventListener('offline', off)
  }, [notify])

  // Voice / recorder errors become toasts (the codes reset to null when the mic next starts, so repeats re-fire).
  const voiceCode = voice.errorCode === 'NETWORK' ? netCode() : voice.errorCode
  useEffect(() => {
    if (voiceCode) notify(voiceCode)
  }, [voiceCode, notify])
  useEffect(() => {
    if (recorder.error) notify(recorder.error)
  }, [recorder.error, notify])

  async function startOver() {
    stopPlayback()
    recorder.cancel()
    voice.cancel()
    spoken.current = false
    notify(null)
    setLines([])
    lastAudio.current = null
    try {
      const s = await newSession()
      setSessionId(s.session_id)
      setView(fromSession(s))
    } catch (e) {
      notify(failure(e))
    }
  }

  async function sessionLost() {
    await startOver()
    notify('SESSION_NOT_FOUND')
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
    notify(r.error_code)
  }

  async function send(input: TurnInput) {
    if (!sessionId || busy) return
    stopPlayback()
    voice.cancel()
    setBusy(true)
    notify(null)
    try {
      const r = await sendTurn(sessionId, input)
      applyTurn(r)
      play(r.reply_text, r.reply_audio, r.language ?? view.language)
    } catch (e) {
      if (e instanceof ApiError && e.status === 404) {
        await sessionLost()
      } else {
        notify(failure(e))
      }
    } finally {
      setBusy(false)
    }
  }

  const ui = toLang(view.language)
  useEffect(() => {
    document.documentElement.lang = ui // screen readers and the Odia line height (index.css :lang) follow the session language
  }, [ui])

  const ended = view.state === 'FINAL' || view.state === 'CANCELLED'
  const micState: MicState =
    voice.state !== 'idle' ? voice.state : busy ? 'thinking' : recorder.recording ? 'listening' : speaking ? 'speaking' : 'idle'
  const typingNeeded = view.showTyping || !!recorder.error || ['MIC_BLOCKED', ...STT_FAILED].includes(voice.errorCode ?? '')
  const listening = recorder.recording || voice.state === 'listening'
  const loading = !sessionId // first load, or it failed
  const toastText = notice ? errorText(notice.code, view.language) : null // null for silent codes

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

  // Above the mic while it is on screen (never covering it); pinned to the bottom on screens with no mic.
  const toast = (className: string) => (
    <Toast message={toastText} id={notice?.n ?? 0} language={view.language} onDismiss={dismiss} className={className} />
  )
  const floating = ended || loading

  return (
    <div className="flex min-h-screen flex-col pb-6" data-session={sessionId ?? ''}>
      <header className="w-full bg-green-800 text-white">
        <div className="page-width flex items-center justify-between gap-2 py-2">
          <div className="min-w-0">
            <h1 className="text-xl font-bold">JanaSathi AI</h1>
            <p className="text-sm">Your Voice, Your Rights</p>
          </div>
          <button
            type="button"
            lang={ui}
            disabled={busy || loading}
            onClick={startOver}
            className="min-h-14 max-w-[48%] rounded-xl border-2 border-white px-3 text-center text-lg font-semibold disabled:opacity-60"
          >
            {STR.startOver[ui]}
          </button>
        </div>
      </header>
      {!ended && !loading && (
        <LanguageBar current={view.language} disabled={busy || listening} onPick={(say) => send({ text: say })} />
      )}

      <DemoBanner config={config} />

      {/*
        Phone: one column, in the `order-*` sequence (mic first so it never moves with the reply length).
        Tablet and up: two columns. Left = progress, reply, what was understood, letters. Right = mic and its controls
        (or, on the final screen, the actions). `contents` lets the children join the single phone column.
      */}
      <main className="page-width flex flex-1 flex-col items-center gap-4 pt-3 md:grid md:grid-cols-2 md:items-start md:gap-x-10 md:pt-6 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
        <div className="contents md:flex md:flex-col md:gap-4">
          <StepDots step={view.step} language={view.language} />

          {loading ? (
            <div lang={ui} className="flex w-full flex-col gap-4 rounded-2xl border-2 border-stone-500 bg-white p-4" aria-busy={!loadFailed}>
              {loadFailed ? (
                <>
                  <p className="text-xl font-semibold">{errorText(netCode(), null)}</p>
                  <button
                    type="button"
                    onClick={() => setAttempt((a) => a + 1)}
                    className="min-h-14 rounded-xl bg-green-800 px-4 text-xl font-bold text-white"
                  >
                    {STR.retry.en}
                  </button>
                </>
              ) : (
                <>
                  <p role="status" className="flex items-center gap-3 text-2xl font-semibold">
                    <Spinner className="h-8 w-8" />
                    {STR.loading.en}
                  </p>
                  <div aria-hidden className="flex animate-pulse flex-col gap-3">
                    <div className="h-6 w-full rounded bg-stone-300" />
                    <div className="h-6 w-2/3 rounded bg-stone-300" />
                  </div>
                </>
              )}
            </div>
          ) : (
            <>
              <div className="order-4 w-full rounded-2xl border-2 border-stone-500 bg-white p-3">
                <p lang={view.language ?? 'en'} className="text-[1.6rem] leading-snug" aria-live="polite">
                  {view.reply}
                </p>
                <button
                  type="button"
                  lang={ui}
                  onClick={() => play(view.reply, lastAudio.current, view.language)}
                  className="mt-2 min-h-14 rounded-xl border-2 border-green-800 px-4 text-lg font-semibold text-green-900"
                >
                  ▶&#xFE0E; {STR.listenAgain[ui]}
                </button>
              </div>
              <SlotChips slots={view.slots} language={view.language} className="order-5" />
              {view.state === 'FINAL' && view.complaint && <ComplaintLetters complaint={view.complaint} language={view.language} />}
              <Transcript lines={lines} language={view.language} className="order-11" />
            </>
          )}
        </div>

        {!loading && (
          <div className={`contents md:flex md:flex-col md:items-center md:gap-4 ${ended ? '' : 'md:sticky md:top-4'}`}>
            {ended ? (
              <>
                {view.state === 'FINAL' && view.complaint && (
                  <ComplaintActions complaint={view.complaint} language={view.language} onError={notify} />
                )}
                <button
                  type="button"
                  lang={ui}
                  disabled={busy}
                  onClick={startOver}
                  className="order-10 min-h-14 w-full rounded-xl bg-green-800 px-4 py-3 text-xl font-bold text-white disabled:opacity-60"
                >
                  {STR.startOver[ui]}
                </button>
              </>
            ) : (
              <>
                {/* md:pt-28 leaves room above the mic for the toast, so it never covers the mic or the header */}
                <div className="relative order-1 flex w-full flex-col items-center md:pt-28">
                  {toast('absolute inset-x-0 bottom-full z-20 mb-3 md:bottom-auto md:top-0 md:mb-0')}
                  <MicButton
                    state={micState}
                    level={recorder.recording ? recorder.level : voice.level}
                    language={view.language}
                    onStart={micStart}
                    onStop={() => {
                      voice.stop()
                      recorder.stop()
                    }}
                    onInterrupt={voice.available ? micStart : stopPlayback}
                  />
                </div>
                {voice.partialText && (voice.state === 'listening' || voice.state === 'thinking') && (
                  <p lang={view.language ?? undefined} className="order-2 w-full rounded-xl bg-stone-100 p-3 text-2xl">
                    {voice.partialText}
                  </p>
                )}
                {typingNeeded && (
                  <TypingBox disabled={busy || listening} language={view.language} onSend={(text) => send({ text })} className="order-3" />
                )}
                {voice.available && (
                  <label lang={ui} className="order-6 flex min-h-14 w-full items-center gap-3 text-lg font-semibold">
                    <input
                      type="checkbox"
                      checked={handsFree}
                      onChange={(e) => {
                        setHandsFree(e.target.checked)
                        if (!e.target.checked && voice.state !== 'listening') voice.releaseMic() // tap-per-turn mode: free the mic now
                      }}
                      className="h-7 w-7 shrink-0 accent-green-800"
                    />
                    {STR.handsFree[ui]}
                  </label>
                )}
                <SampleButtons
                  demo={!!config?.demo_mode}
                  disabled={busy || listening}
                  language={view.language}
                  onSample={(sample) => send({ sample })}
                  className="order-7"
                />
              </>
            )}
          </div>
        )}

        {floating && toast('fixed inset-x-4 bottom-4 z-20 mx-auto max-w-md')}
      </main>
    </div>
  )
}
