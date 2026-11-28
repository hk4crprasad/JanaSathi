import { useEffect, useRef, useState } from 'react'
import type { TurnResponse } from './api'
import { speak, stopSpeaking } from './speak'

export type VoiceState = 'idle' | 'listening' | 'thinking' | 'speaking'

export interface Options {
  sessionId: string | null
  language: string | null
  autoListen: boolean // re-open the mic by itself after each spoken reply
  expectAudio: boolean // server TTS is configured: wait for its audio before using the browser voice
  onTurn: (turn: TurnResponse) => void
  onSessionLost: () => void // server does not know this session: make a new one
}

interface Snapshot {
  state: VoiceState
  level: number // 0..1 mic volume
  partialText: string
  errorCode: string | null // MIC_BLOCKED, NETWORK or the server's error_code
  available: boolean // false -> App uses the REST recorder
}

type Msg =
  | { type: 'listening' | 'speech_start' | 'audio_end' | 'pong' | 'no_audio' }
  | { type: 'partial' | 'final'; text: string }
  | ({ type: 'turn' } & TurnResponse)
  | { type: 'audio_start'; sample_rate?: number }
  | { type: 'audio'; pcm: string }
  | { type: 'reply_audio'; data_url: string }
  | { type: 'error'; error_code: string }

const NO_SPEECH_MS = 6_000 // no speech_start this long after the mic opens -> stop, server answers NO_SPEECH
const MAX_LISTEN_MS = 25_000
const THINK_MAX_MS = 25_000 // stop/final sent but no turn came back
// Sarvam TTS can take ~2 s after the turn (LLM + synthesis); falling back too early plays the robotic browser voice
// and drops the real audio. The backend always sends audio, reply_audio, or gives up within its own timeouts.
const AUDIO_WAIT_MS = 6_000
const RELISTEN_MS = 400
const MAX_EMPTY = 2 // silent turns in a row before hands-free stops: one spoken re-prompt, then one long quiet wait
const OPEN_WAIT_MS = 3_000 // a tap waits this long for the socket before using the REST recorder
const LISTENING_WAIT_MS = 5_000 // the server answers "listening" only after its STT session opens (0.3-1 s)
const PING_MS = 20_000
const WS_FAILS_BEFORE_REST = 2

const INITIAL: Snapshot = { state: 'idle', level: 0, partialText: '', errorCode: null, available: true }

/** Plain class so the socket/audio plumbing needs no hook dependency juggling; the hook below just mirrors its snapshot. */
class VoiceClient {
  snap = INITIAL
  private getOpts: () => Options
  private emit: (s: Snapshot) => void

  private ws: WebSocket | null = null
  private connId = 0 // bumped on dispose so late socket events are ignored
  private failures = 0 // sockets that never opened
  private ping = 0
  private retry = 0
  private ctx: AudioContext | null = null // one context for capture and playback, unlocked by the first tap
  private workletReady = false
  // The mic stays open for the whole conversation (re-opening it every turn flashes the mic indicator and beeps on
  // Android); between turns we only stop sending its audio.
  private mic: { stream: MediaStream; src: MediaStreamAudioSourceNode; node: AudioWorkletNode } | null = null
  private sending = false
  private timers = new Map<string, number>()
  private startSeq = 0 // bumped by cancel() so an in-flight start() gives up
  private stopRequested = false // released before the mic was ready (hold-to-talk)
  private handshake: ((code: string) => void) | null = null // pending start -> listening | error
  private turnSeq = 0
  private dropAudioFor = -1 // turn whose audio is ignored (user interrupted it, or a new start cancelled it)
  private gen = 0 // bumped whenever playback is replaced or stopped
  private sources = new Set<AudioBufferSourceNode>()
  private nextAt = 0
  private rate = 24000
  private ctxPlaying = false
  private audioEnded = false
  private reply: { text: string; language: string | null; listen: boolean } | null = null
  private empty = 0

  constructor(getOpts: () => Options, emit: (s: Snapshot) => void) {
    this.getOpts = getOpts
    this.emit = emit
  }

  private set(patch: Partial<Snapshot>) {
    if ((Object.keys(patch) as (keyof Snapshot)[]).every((k) => this.snap[k] === patch[k])) return
    this.snap = { ...this.snap, ...patch }
    this.emit(this.snap)
  }

  private arm(name: string, ms: number, fn: () => void) {
    this.clear(name)
    this.timers.set(name, window.setTimeout(fn, ms))
  }

  private clear(name: string) {
    clearTimeout(this.timers.get(name))
    this.timers.delete(name)
  }

  private audioCtx() {
    // 'playback' = larger output buffers: no crackle on cheap Android phones (capture latency doesn't matter here)
    this.ctx ??= new AudioContext({ latencyHint: 'playback' })
    if (this.ctx.state === 'suspended') void this.ctx.resume()
    return this.ctx
  }

  // ---- socket ----

  connect(sessionId: string) {
    this.dispose()
    if (!this.snap.available) return
    const id = this.connId
    let tries = 0
    const open = () => {
      const url = `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws/voice?session_id=${encodeURIComponent(sessionId)}`
      const ws = new WebSocket(url)
      let opened = false
      this.ws = ws
      ws.onopen = () => {
        opened = true
        tries = 0
        this.failures = 0
      }
      ws.onmessage = (e) => {
        if (id !== this.connId || typeof e.data !== 'string') return
        try {
          this.onMessage(JSON.parse(e.data) as Msg)
        } catch (err) {
          console.error('voice message', err)
        }
      }
      ws.onclose = () => {
        if (id !== this.connId) return
        this.ws = null
        if (!opened && ++this.failures >= WS_FAILS_BEFORE_REST) return this.markUnavailable()
        this.onDrop()
        this.retry = window.setTimeout(open, Math.min(8000, 1000 * 2 ** tries++))
      }
    }
    open()
    this.ping = window.setInterval(() => this.ws?.readyState === WebSocket.OPEN && this.ws.send('{"type":"ping"}'), PING_MS)
  }

  dispose() {
    this.connId++
    clearInterval(this.ping)
    clearTimeout(this.retry)
    const ws = this.ws
    this.ws = null
    if (ws) {
      ws.onclose = null
      ws.close()
    }
  }

  private waitOpen() {
    return new Promise<WebSocket | null>((resolve) => {
      const t0 = Date.now()
      const poll = () => {
        if (this.ws?.readyState === WebSocket.OPEN) resolve(this.ws)
        else if (!this.snap.available || Date.now() - t0 > OPEN_WAIT_MS) resolve(null)
        else setTimeout(poll, 100)
      }
      poll()
    })
  }

  private markUnavailable() {
    this.dispose()
    this.handshake?.('STREAMING_UNAVAILABLE')
    if (this.snap.state === 'listening' || this.snap.state === 'thinking') this.fail(null)
    this.set({ available: false })
  }

  // The socket dropped (it reconnects by itself).
  private onDrop() {
    if (this.ctxPlaying) this.endAudio() // audio_end will never come: finish what is buffered
    if (this.snap.state === 'listening' || this.snap.state === 'thinking') this.fail('NETWORK')
  }

  // ---- listening ----

  start = async (): Promise<boolean> => {
    if (this.snap.state !== 'idle') return true
    this.clear('relisten')
    const tok = ++this.startSeq
    const live = () => tok === this.startSeq
    this.stopRequested = false
    this.set({ state: 'listening', level: 0, partialText: '', errorCode: null })
    // true = handled (even if with an error); false = caller should use the REST recorder
    const bail = (code: string | null, handled: boolean) => {
      if (live()) this.fail(code)
      return handled
    }

    const ws = await this.waitOpen()
    if (!live()) return true
    if (!ws) return bail(null, false)
    const mic = await this.openMic()
    if (mic === 'MIC_BLOCKED') return bail('MIC_BLOCKED', true)
    if (mic === 'NO_WORKLET') {
      this.markUnavailable() // no AudioWorklet (old browser): REST recorder
      return bail(null, false)
    }
    if (!live()) return bail(null, true)
    // Stream right away: the backend buffers frames until its STT session is open and only then says "listening".
    const confirmed = new Promise<string>((resolve) => {
      this.handshake = resolve
      this.arm('handshake', LISTENING_WAIT_MS, () => resolve('TIMEOUT'))
    })
    this.dropAudioFor = this.turnSeq // a new start cancels the server's reply: ignore its stale audio
    ws.send('{"type":"start"}')
    this.sending = true
    this.arm('noSpeech', this.noSpeechMs(), this.endListening)
    this.arm('max', MAX_LISTEN_MS, this.endListening)
    if (this.stopRequested) this.endListening()

    const code = await confirmed
    this.handshake = null
    this.clear('handshake')
    if (!live()) return true
    if (code === 'STREAMING_UNAVAILABLE') {
      this.markUnavailable() // e.g. demo mode: REST recorder for this tap
      return false
    }
    if (code !== 'listening' && code !== 'TIMEOUT') this.fail(code) // e.g. STT_AUTH
    return true
  }

  /** Open the mic once and keep it; frames reach the server only while `sending`. */
  // Echo cancellation is off on purpose: with it, Android switches to 'voice call' audio mode while the mic is open and
  // replies sound broken. We don't need it: no mic audio is sent while a reply plays.
  private async openMic(): Promise<'ok' | 'MIC_BLOCKED' | 'NO_WORKLET'> {
    if (this.mic?.stream.active) return 'ok'
    this.releaseMic()
    const ctx = this.audioCtx()
    let stream: MediaStream
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: true, autoGainControl: true } })
    } catch {
      return 'MIC_BLOCKED'
    }
    try {
      if (!this.workletReady) await ctx.audioWorklet.addModule('/pcm-worklet.js')
      this.workletReady = true
    } catch {
      stream.getTracks().forEach((t) => t.stop())
      return 'NO_WORKLET'
    }
    const src = ctx.createMediaStreamSource(stream)
    const node = new AudioWorkletNode(ctx, 'pcm-capture')
    node.port.onmessage = (e: MessageEvent<{ pcm: ArrayBuffer; rms: number }>) => {
      if (!this.sending) return
      if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(e.data.pcm)
      this.set({ level: Math.min(1, Math.round(e.data.rms * 6 * 20) / 20) }) // rounded so React skips most renders
    }
    src.connect(node)
    node.connect(ctx.destination) // output is silence; some browsers only run connected nodes
    this.mic = { stream, src, node }
    return 'ok'
  }

  /** Close the mic for real (conversation over, Start over, hands-free off, errors). */
  releaseMic = () => {
    this.stopCapture()
    const m = this.mic
    this.mic = null
    if (m) {
      m.node.port.onmessage = null
      m.src.disconnect()
      m.node.disconnect()
      m.stream.getTracks().forEach((t) => t.stop())
    }
  }

  // First silence gets the spoken "I didn't hear anything"; after that, wait quietly instead of nagging every 6 s.
  private noSpeechMs() {
    return this.empty ? MAX_LISTEN_MS : NO_SPEECH_MS
  }

  stop = () => {
    if (this.sending) this.endListening()
    else if (this.snap.state === 'listening') this.stopRequested = true
  }

  // User tapped stop (or a timer fired): the server finalizes and answers with a turn.
  private endListening = () => {
    if (this.snap.state !== 'listening' || !this.sending) return
    if (this.ws?.readyState === WebSocket.OPEN) this.ws.send('{"type":"stop"}')
    this.stopCapture()
    this.set({ state: 'thinking' })
    this.arm('think', THINK_MAX_MS, () => this.fail('NETWORK'))
  }

  // Stop sending mic audio (the mic itself stays open between turns).
  private stopCapture() {
    this.clear('noSpeech')
    this.clear('max')
    this.sending = false
    this.set({ level: 0 })
  }

  private fail(code: string | null) {
    this.releaseMic()
    this.clear('think')
    this.reply = null
    this.set({ state: 'idle', errorCode: code })
  }

  // ---- server messages ----

  private onMessage(m: Msg) {
    switch (m.type) {
      case 'listening':
        this.handshake?.('listening')
        if (this.timers.has('noSpeech')) this.arm('noSpeech', this.noSpeechMs(), this.endListening) // count from when the server really listens
        break
      case 'speech_start':
        this.clear('noSpeech')
        break
      case 'partial':
        // Sarvam partials briefly shrink back before growing again; keep the longer one so the text doesn't flicker
        if (this.snap.state === 'listening' && !this.snap.partialText.startsWith(m.text)) this.set({ partialText: m.text })
        break
      case 'final':
        if (this.snap.state === 'listening' || this.snap.state === 'thinking') {
          this.stopCapture() // stop sending mic audio right away
          this.set({ state: 'thinking', partialText: m.text })
          this.arm('think', THINK_MAX_MS, () => this.fail('NETWORK'))
        }
        break
      case 'turn':
        this.onTurn(m)
        break
      case 'audio_start':
        if (!this.expectingAudio()) break
        this.clear('audio')
        this.beginAudio(m.sample_rate ?? 24000)
        break
      case 'audio':
        if (this.dropAudioFor !== this.turnSeq && this.ctxPlaying) this.schedule(m.pcm)
        break
      case 'audio_end':
        if (this.dropAudioFor !== this.turnSeq && this.ctxPlaying) this.endAudio()
        break
      case 'no_audio':
        if (this.expectingAudio()) this.say()
        break
      case 'reply_audio':
        if (!this.expectingAudio()) break
        this.clear('audio')
        void this.playDataUrl(m.data_url)
        break
      case 'error':
        if (m.error_code === 'SESSION_NOT_FOUND') {
          this.dispose() // no reconnecting to a dead session
          this.cancel()
          this.getOpts().onSessionLost()
        } else if (this.handshake) this.handshake(m.error_code)
        else if (m.error_code === 'STREAMING_UNAVAILABLE') this.markUnavailable()
        else this.fail(m.error_code)
        break
    }
  }

  // Audio belongs to a reply only between its "turn" and the end of playback, and not after the user interrupted it.
  private expectingAudio() {
    return this.reply !== null && this.dropAudioFor !== this.turnSeq
  }

  private onTurn(t: TurnResponse) {
    this.clear('think')
    this.turnSeq++
    this.stopCapture()
    this.empty = t.transcript.trim() ? 0 : this.empty + 1
    const ended = t.state === 'FINAL' || t.state === 'CANCELLED'
    const listen = !ended && !t.show_typing && this.empty < MAX_EMPTY && this.getOpts().autoListen
    if (!listen) this.releaseMic() // nothing more to hear: let the phone's mic indicator go off
    this.reply = { text: t.reply_text, language: t.language, listen }
    this.set({ state: 'thinking', partialText: '' })
    this.getOpts().onTurn(t)
    if (t.reply_audio) void this.playDataUrl(t.reply_audio)
    else if (this.getOpts().expectAudio) this.arm('audio', AUDIO_WAIT_MS, () => this.say())
    else this.say()
  }

  // ---- playback ----

  /** Unlock audio inside a tap (autoplay policy, iOS). */
  unlock = () => {
    this.audioCtx()
  }

  /** Speak the current reply on the first tap (the greeting), then listen. Also asks for the mic now, inside the gesture. */
  greet = (text: string, language: string | null) => {
    this.reply = { text, language, listen: true }
    this.say()
    void this.openMic().then((r) => r === 'MIC_BLOCKED' && this.set({ errorCode: 'MIC_BLOCKED' })) // inside the tap (iOS)
  }

  private newPlayback() {
    for (const s of this.sources) {
      s.onended = null
      try {
        s.stop()
      } catch {
        // already stopped
      }
    }
    this.sources.clear()
    this.ctxPlaying = false
    this.audioEnded = false
    return ++this.gen
  }

  // Browser voice (speechSynthesis), used when the server sends no audio.
  private say() {
    this.clear('audio')
    const text = this.reply?.text ?? ''
    const lang = this.reply?.language ?? this.getOpts().language
    const gen = this.newPlayback()
    this.set({ state: 'speaking' })
    // some phones never fire onend for a language without a voice: don't wait forever
    const watchdog = new Promise<void>((r) => setTimeout(r, Math.min(40_000, 4_000 + text.length * 120)))
    void Promise.race([speak(text, null, lang), watchdog]).then(() => {
      if (gen !== this.gen) return
      stopSpeaking()
      this.finishReply()
    })
  }

  private beginAudio(rate: number) {
    stopSpeaking()
    const gen = this.newPlayback()
    this.ctxPlaying = true
    this.rate = rate
    this.nextAt = this.audioCtx().currentTime + 0.3 // jitter cushion: chunks arriving a bit late over mobile data leave no gap
    this.set({ state: 'speaking' })
    return gen
  }

  private play(buf: AudioBuffer) {
    const ctx = this.audioCtx()
    const src = ctx.createBufferSource()
    src.buffer = buf
    src.connect(ctx.destination)
    // gapless: start exactly where the previous chunk ends; after an underrun, re-buffer a little instead of stuttering
    const at = this.nextAt > ctx.currentTime ? this.nextAt : ctx.currentTime + 0.15
    src.start(at)
    this.nextAt = at + buf.duration
    this.sources.add(src)
    const gen = this.gen
    src.onended = () => {
      this.sources.delete(src)
      if (gen === this.gen && this.audioEnded && !this.sources.size) this.finishReply()
    }
  }

  private schedule(b64: string) {
    const bin = atob(b64)
    const n = bin.length >> 1
    const pcm = new Float32Array(n)
    for (let i = 0; i < n; i++) {
      const v = (bin.charCodeAt(2 * i + 1) << 8) | bin.charCodeAt(2 * i) // PCM16LE
      pcm[i] = (v >= 0x8000 ? v - 0x10000 : v) / 32768
    }
    const buf = this.audioCtx().createBuffer(1, n, this.rate)
    buf.copyToChannel(pcm, 0)
    this.play(buf)
  }

  private endAudio() {
    this.audioEnded = true
    if (!this.sources.size) this.finishReply()
  }

  private async playDataUrl(url: string) {
    const gen = this.beginAudio(this.rate)
    try {
      const data = await (await fetch(url)).arrayBuffer()
      const buf = await this.audioCtx().decodeAudioData(data)
      if (gen !== this.gen) return
      this.play(buf)
      this.endAudio()
    } catch {
      if (gen === this.gen) this.say()
    }
  }

  private finishReply() {
    this.ctxPlaying = false
    this.set({ state: 'idle' })
    const r = this.reply
    this.reply = null
    if (r?.listen && this.getOpts().autoListen) this.arm('relisten', RELISTEN_MS, () => !document.hidden && void this.start())
  }

  /** Stop the reply (tap while it speaks). The caller usually starts listening next. */
  interrupt = () => {
    this.dropAudioFor = this.turnSeq // the server may still be streaming this reply
    this.clear('audio')
    this.clear('relisten')
    if (this.reply || this.snap.state === 'speaking') this.set({ state: 'idle' })
    this.reply = null
    this.newPlayback()
    stopSpeaking()
  }

  /** Drop everything in flight (Start over, typed turn, unmount). */
  cancel = () => {
    this.startSeq++
    this.interrupt()
    this.releaseMic()
    this.clear('think')
    this.empty = 0
    if (this.snap.state !== 'idle') this.set({ state: 'idle' })
  }
}

export function useStreamingVoice(opts: Options) {
  const optsRef = useRef(opts)
  useEffect(() => {
    optsRef.current = opts
  })
  const [snap, setSnap] = useState<Snapshot>(INITIAL)
  const [client] = useState(() => new VoiceClient(() => optsRef.current, setSnap))
  const { sessionId } = opts

  useEffect(() => {
    if (sessionId) client.connect(sessionId)
    return () => client.dispose()
  }, [client, sessionId])
  useEffect(
    () => () => {
      client.cancel()
      stopSpeaking()
    },
    [client],
  )

  return { ...snap, start: client.start, stop: client.stop, unlock: client.unlock, greet: client.greet, interrupt: client.interrupt, cancel: client.cancel, releaseMic: client.releaseMic }
}
