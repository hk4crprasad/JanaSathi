import type { Slots } from '../api'

// What the assistant has understood so far; yellow = still to be confirmed.
export default function SlotChips({ slots }: { slots: Slots }) {
  const entries = Object.entries(slots)
  if (entries.length === 0) return null
  return (
    <ul className="flex w-full flex-wrap gap-2" aria-label="What I understood">
      {entries.map(([name, s]) => (
        <li
          key={name}
          className={`rounded-full border-2 px-3 py-1 text-base ${
            s.confirmed ? 'border-green-800 bg-green-100' : 'border-yellow-700 bg-yellow-100'
          }`}
        >
          {name}: {s.value}
          {s.confirmed ? '' : ' ?'}
        </li>
      ))}
    </ul>
  )
}
