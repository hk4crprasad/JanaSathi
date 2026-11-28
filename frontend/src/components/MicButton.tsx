import { useRef } from 'react'
import type { MouseEvent, PointerEvent } from 'react'

export type MicState = 'idle' | 'listening' | 'thinking' | 'speaking'

interface Props {
  state: MicState
  level?: number // 0..1 mic volume, drives the outer ring
  disabled?: boolean
  onStart: () => void
  onStop: () => void
  onInterrupt: () => void // tapped while the reply is playing
}

const HOLD_MS = 300 // press longer than this = hold-to-talk, release sends

const LABEL: Record<MicState, string> = {
  idle: 'Tap to speak',
  listening: 'Listening... tap to stop',
  thinking: 'Thinking...',
  speaking: 'Speaking... tap to stop',
}

const COLOR: Record<MicState, string> = {
  idle: 'bg-green-800 active:bg-green-900',
  listening: 'bg-red-700',
  thinking: 'bg-stone-700',
  speaking: 'bg-blue-800',
}

export default function MicButton({ state, level = 0, disabled, onStart, onStop, onInterrupt }: Props) {
  const ring = Math.min(Math.max(level, 0), 1)
  const pressStart = useRef(0) // set only when this press started the recording

  const toggle = () => {
    if (state === 'idle') onStart()
    else if (state === 'listening') onStop()
    else if (state === 'speaking') onInterrupt()
  }
  const down = (e: PointerEvent<HTMLButtonElement>) => {
    e.currentTarget.setPointerCapture(e.pointerId)
    pressStart.current = state === 'idle' ? Date.now() : 0
    toggle()
  }
  const up = () => {
    if (pressStart.current && Date.now() - pressStart.current > HOLD_MS) onStop()
    pressStart.current = 0
  }
  // keyboard / screen reader activation (detail 0); pointer presses are handled above
  const click = (e: MouseEvent) => e.detail === 0 && toggle()

  return (
    <div className="flex flex-col items-center gap-4">
      <div className="relative flex h-[min(70vw,280px)] w-[min(70vw,280px)] items-center justify-center">
        {/* volume ring */}
        <span
          aria-hidden
          className="absolute inset-0 rounded-full bg-red-300 transition-transform duration-100"
          style={{ transform: `scale(${1 + ring * 0.25})`, opacity: state === 'listening' ? 0.6 : 0 }}
        />
        <button
          type="button"
          aria-label={LABEL[state]}
          aria-pressed={state === 'listening'}
          disabled={disabled || state === 'thinking'}
          onPointerDown={down}
          onPointerUp={up}
          onPointerCancel={up}
          onContextMenu={(e) => e.preventDefault()}
          onClick={click}
          className={`relative flex h-full w-full touch-none select-none items-center justify-center rounded-full text-white shadow-xl [-webkit-touch-callout:none] focus:outline-none focus-visible:ring-8 focus-visible:ring-yellow-300 ${COLOR[state]} ${
            state === 'thinking' ? 'animate-pulse' : ''
          }`}
        >
          <svg viewBox="0 0 24 24" className="h-1/2 w-1/2" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
            <rect x="9" y="2" width="6" height="12" rx="3" fill="currentColor" />
            <path d="M5 11a7 7 0 0 0 14 0M12 18v4M8 22h8" />
          </svg>
        </button>
      </div>
      <p className="text-xl font-semibold" aria-live="polite">
        {LABEL[state]}
      </p>
      {state === 'idle' && <p className="-mt-3 text-base text-stone-700">or hold the button while you talk</p>}
    </div>
  )
}
