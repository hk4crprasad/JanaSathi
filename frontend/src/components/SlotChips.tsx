import type { Slots } from '../api'
import { CATEGORY, SLOT_LABEL, STR, toLang } from '../strings'

// What the assistant has understood so far; yellow = still to be confirmed.
export default function SlotChips({ slots, language, className }: { slots: Slots; language: string | null; className: string }) {
  const ui = toLang(language)
  const entries = Object.entries(slots).filter(([name]) => name !== 'issue') // the raw issue sentence is in the transcript
  if (entries.length === 0) return null
  return (
    <ul className={`flex w-full flex-wrap gap-2 ${className}`} aria-label={STR.understood[ui]}>
      {entries.map(([name, s]) => (
        <li
          key={name}
          className={`rounded-full border-2 px-3 py-1 text-lg ${
            s.confirmed ? 'border-green-800 bg-green-100' : 'border-yellow-700 bg-yellow-100'
          }`}
        >
          <span lang={ui}>{SLOT_LABEL[name]?.[ui] ?? name}</span>: {name === 'category' ? (CATEGORY[s.value]?.[ui] ?? s.value) : s.value}
          {s.confirmed ? '' : ' ?'}
        </li>
      ))}
    </ul>
  )
}
