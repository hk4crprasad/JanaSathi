import { useState } from 'react'
import type { FormEvent } from 'react'

export default function TypingBox({ disabled, onSend }: { disabled?: boolean; onSend: (text: string) => void }) {
  const [text, setText] = useState('')
  const submit = (e: FormEvent) => {
    e.preventDefault()
    const t = text.trim()
    if (!t) return
    onSend(t)
    setText('')
  }
  return (
    <form onSubmit={submit} className="flex w-full flex-col gap-2">
      <label htmlFor="typing" className="text-lg font-semibold">
        Or type here
      </label>
      <div className="flex gap-2">
        <input
          id="typing"
          value={text}
          onChange={(e) => setText(e.target.value)}
          className="min-h-14 min-w-0 flex-1 rounded-xl border-2 border-stone-600 bg-white px-3 text-xl"
        />
        <button
          type="submit"
          disabled={disabled}
          className="min-h-14 rounded-xl bg-green-800 px-6 text-xl font-bold text-white disabled:opacity-50"
        >
          Send
        </button>
      </div>
    </form>
  )
}
