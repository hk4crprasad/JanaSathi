const LANG: Record<string, string> = { or: 'or-IN', hi: 'hi-IN', en: 'en-IN' }

let stopCurrent: (() => void) | null = null

export function stopSpeaking() {
  stopCurrent?.()
}

/** Plays the reply audio, or speaks the text with the browser voice. Resolves when it ends or is stopped. */
export function speak(text: string, audioUrl: string | null, language: string | null): Promise<void> {
  stopSpeaking()
  return new Promise<void>((resolve) => {
    let audio: HTMLAudioElement | undefined
    const synth = window.speechSynthesis
    const finish = () => {
      if (stopCurrent === stop) stopCurrent = null // a newer playback may already own it
      resolve()
    }
    const stop = () => {
      audio?.pause()
      synth?.cancel()
      finish()
    }
    stopCurrent = stop

    if (audioUrl) {
      audio = new Audio(audioUrl)
      audio.onended = audio.onerror = finish
      audio.play().catch(finish) // autoplay blocked before the first tap: ignore
      return
    }
    if (!synth || !text) return finish()
    const lang = LANG[language ?? ''] ?? 'en-IN'
    const voices = synth.getVoices()
    const u = new SpeechSynthesisUtterance(text)
    u.lang = lang // even with no matching voice, the engine may still handle it
    u.voice =
      voices.find((v) => v.lang.replace('_', '-').toLowerCase() === lang.toLowerCase()) ??
      voices.find((v) => v.lang.toLowerCase().startsWith(lang.slice(0, 2))) ??
      null
    u.onend = u.onerror = finish
    synth.cancel()
    synth.speak(u)
  })
}
