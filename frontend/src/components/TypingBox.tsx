import { useState } from 'react'
import type { FormEvent } from 'react'
import { STR, toLang } from '../strings'

interface Props {
  disabled?: boolean
  language: string | null
  className: string
  onSend: (text: string) => void
}

export default function TypingBox({ disabled, language, className, onSend }: Props) {
  const [text, setText] = useState('')
  const ui = toLang(language)
  const submit = (e: FormEvent) => {
    e.preventDefault()
    const t = text.trim()
    if (!t) return
    onSend(t)
    setText('')
  }
  return (
    <form onSubmit={submit} lang={ui} className={`flex w-full flex-col gap-2 ${className}`}>
      <label htmlFor="typing" className="text-lg font-semibold">
        {STR.typeHere[ui]}
      </label>
      <div className="flex gap-2">
        <input
          id="typing"
          value={text}
          placeholder={STR.typePlaceholder[ui]}
          onChange={(e) => setText(e.target.value)}
          className="min-h-14 min-w-0 flex-1 rounded-xl border-2 border-stone-600 bg-white px-3 text-xl placeholder:text-stone-600"
        />
        <button
          type="submit"
          disabled={disabled}
          className="min-h-14 rounded-xl bg-green-800 px-5 text-xl font-bold text-white disabled:opacity-50"
        >
          {STR.send[ui]}
        </button>
      </div>
    </form>
  )
}
