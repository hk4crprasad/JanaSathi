import { useEffect } from 'react'
import { STR, toLang } from '../strings'

const SHOW_MS = 5_000

interface Props {
  message: string | null
  id: number // changes with every new notice so the timer restarts
  language: string | null
  onDismiss: () => void
  className?: string // where the caller wants it: above the mic, or fixed at the bottom on the final screen
}

// The live region stays mounted so screen readers announce each new message.
export default function Toast({ message, id, language, onDismiss, className = '' }: Props) {
  useEffect(() => {
    if (!message) return
    const t = setTimeout(onDismiss, SHOW_MS)
    return () => clearTimeout(t)
  }, [message, id, onDismiss])

  return (
    <div aria-live="polite" className={className}>
      {message && (
        <button
          type="button"
          onClick={onDismiss}
          lang={language ?? 'en'}
          className="flex min-h-14 w-full items-start gap-3 rounded-2xl border-2 border-white bg-red-900 p-4 text-left text-xl font-semibold text-white shadow-xl"
        >
          <span className="flex-1">{message}</span>
          <span aria-hidden className="text-3xl leading-none">
            ×
          </span>
          <span className="sr-only">{STR.dismiss[toLang(language)]}</span>
        </button>
      )}
    </div>
  )
}
