import { STR, toLang } from '../strings'

// step: 0..4 = current step, -1 = cancelled (all grey)
export default function StepDots({ step, language }: { step: number; language: string | null }) {
  const ui = toLang(language)
  const labels = STR.steps[ui]
  const cancelled = step < 0
  return (
    <div className="flex w-full flex-col items-center gap-1">
      <ol className="flex w-full justify-between" aria-label={STR.progress[ui]}>
        {labels.map((label, i) => {
          const current = i === step
          const done = !cancelled && i < step
          const dot = current ? 'bg-green-800 ring-4 ring-green-300' : done ? 'bg-green-800' : 'bg-stone-500'
          return (
            <li key={i} aria-current={current ? 'step' : undefined} className="flex min-w-0 flex-1 flex-col items-center gap-1">
              <span className={`h-5 w-5 rounded-full ${dot}`} />
              <span className={`text-center text-sm ${current ? 'font-bold text-black' : 'text-stone-700'}`}>{label}</span>
            </li>
          )
        })}
      </ol>
      {cancelled ? (
        <p lang={ui} className="rounded-xl border-2 border-red-800 bg-red-100 px-3 py-1 text-lg font-bold text-red-900">
          × {STR.cancelled[ui]} – {STR.cancelledHelp[ui]}
        </p>
      ) : (
        <p lang={ui} className="text-lg font-semibold">
          {STR.stepLine[ui].replace('{n}', String(step + 1)).replace('{label}', labels[step])}
        </p>
      )}
    </div>
  )
}
