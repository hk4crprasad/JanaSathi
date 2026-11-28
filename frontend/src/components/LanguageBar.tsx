import type { Lang } from '../strings'

// Each choice is sent as an ordinary turn ("Odia"); the engine switches language in any state and re-asks the question.
const CHOICES: { lang: Lang; label: string; say: string }[] = [
  { lang: 'or', label: 'ଓଡ଼ିଆ', say: 'Odia' },
  { lang: 'hi', label: 'हिंदी', say: 'Hindi' },
  { lang: 'en', label: 'English', say: 'English' },
]

type Props = { current: string | null; disabled: boolean; onPick: (say: string) => void }

export default function LanguageBar({ current, disabled, onPick }: Props) {
  return (
    <div role="group" aria-label="Language / ଭାଷା / भाषा" className="page-width flex gap-2 py-2">
      {CHOICES.map((c) => {
        const on = current === c.lang
        return (
          <button
            key={c.lang}
            type="button"
            lang={c.lang}
            aria-pressed={on}
            disabled={disabled || on}
            onClick={() => onPick(c.say)}
            className={`min-h-14 flex-1 rounded-xl border-2 text-lg font-semibold ${
              on ? 'border-green-800 bg-green-800 text-white' : 'border-stone-500 bg-white text-stone-900 disabled:opacity-60'
            }`}
          >
            {c.label}
          </button>
        )
      })}
    </div>
  )
}
