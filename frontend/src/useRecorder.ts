import { useCallback, useEffect, useRef, useState } from 'react'

export type RecorderResult = { blob: Blob } | { silence: true }

const MAX_MS = 25_000 // Sarvam REST limit is ~30 s
const SILENCE_MS = 6_000 // no speech this long after start -> give up
const SPEECH_RMS = 0.04
const MIC_BLOCKED = 'Microphone blocked — use the typing box'

type Finish = 'send' | 'silence' | 'discard'

/** Records one utterance. onDone gets the audio blob, or {silence:true} when nothing was said for 6 s. */
export function useRecorder(onDone: (r: RecorderResult) => void) {
  const [recording, setRecording] = useState(false)
  const [level, setLevel] = useState(0) // 0..1, for the volume ring
  const [error, setError] = useState<string | null>(null)
  const finishRef = useRef<((how: Finish) => void) | null>(null)
  const starting = useRef(false) // waiting on the permission prompt
  const cancelStart = useRef(false)
  const onDoneRef = useRef(onDone)
  useEffect(() => {
    onDoneRef.current = onDone
  })

  const start = useCallback(async () => {
    if (finishRef.current || starting.current) return
    starting.current = true
    cancelStart.current = false
    setError(null)
    let stream: MediaStream | undefined
    let ctx: AudioContext | undefined
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } })
      if (cancelStart.current) {
        stream.getTracks().forEach((t) => t.stop())
        return
      }
      const mime = 'audio/webm;codecs=opus'
      const rec = new MediaRecorder(stream, MediaRecorder.isTypeSupported(mime) ? { mimeType: mime } : undefined)
      ctx = new AudioContext()
      void ctx.resume()
      const analyser = ctx.createAnalyser()
      analyser.fftSize = 1024
      ctx.createMediaStreamSource(stream).connect(analyser)

      const s = stream
      const c = ctx
      const samples = new Float32Array(analyser.fftSize)
      const chunks: Blob[] = []
      const t0 = performance.now()
      let heardSpeech = false
      let done = false
      let raf = 0

      const cleanup = (how: Finish) => {
        s.getTracks().forEach((t) => t.stop())
        void c.close()
        setRecording(false)
        setLevel(0)
        const blob = new Blob(chunks, { type: rec.mimeType })
        if (how === 'send' && blob.size > 0) onDoneRef.current({ blob })
        else if (how !== 'discard') onDoneRef.current({ silence: true })
      }
      const finish = (how: Finish) => {
        if (done) return
        done = true
        cancelAnimationFrame(raf)
        clearTimeout(cap)
        finishRef.current = null
        if (rec.state === 'inactive') return cleanup(how)
        rec.onstop = () => cleanup(how)
        rec.stop()
      }
      const cap = setTimeout(() => finish('send'), MAX_MS)
      const tick = () => {
        analyser.getFloatTimeDomainData(samples)
        let sum = 0
        for (const v of samples) sum += v * v
        const rms = Math.sqrt(sum / samples.length)
        setLevel(Math.min(1, Math.round(rms * 6 * 20) / 20)) // rounded so React skips most re-renders
        if (rms > SPEECH_RMS) heardSpeech = true
        if (!heardSpeech && performance.now() - t0 > SILENCE_MS) return finish('silence')
        raf = requestAnimationFrame(tick)
      }

      rec.ondataavailable = (e) => e.data.size > 0 && chunks.push(e.data)
      rec.start()
      finishRef.current = finish
      setRecording(true)
      raf = requestAnimationFrame(tick)
    } catch {
      stream?.getTracks().forEach((t) => t.stop())
      void ctx?.close()
      setError(MIC_BLOCKED)
    } finally {
      starting.current = false
    }
  }, [])

  const stop = useCallback(() => {
    cancelStart.current = starting.current // released before the mic was granted
    finishRef.current?.('send')
  }, [])

  const cancel = useCallback(() => {
    cancelStart.current = starting.current
    finishRef.current?.('discard')
  }, [])

  useEffect(() => () => finishRef.current?.('discard'), [])

  return { recording, level, error, start, stop, cancel }
}
