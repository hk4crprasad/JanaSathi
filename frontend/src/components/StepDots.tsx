const LABELS = ['Start', 'Issue', 'Details', 'Review', 'Done']

// step: 0..4 = current step, -1 = cancelled (all grey)
export default function StepDots({ step }: { step: number }) {
  return (
    <ol className="flex w-full max-w-sm justify-between px-2" aria-label="Progress">
      {LABELS.map((label, i) => {
        const current = i === step
        const done = step >= 0 && i < step
        const dot = current ? 'bg-green-800 ring-4 ring-green-300' : done ? 'bg-green-800' : 'bg-stone-400'
        return (
          <li
            key={label}
            aria-current={current ? 'step' : undefined}
            className="flex w-14 flex-col items-center gap-1"
          >
            <span className={`h-4 w-4 rounded-full ${dot}`} />
            <span className={`text-xs ${current ? 'font-bold text-black' : 'text-stone-600'}`}>{label}</span>
          </li>
        )
      })}
    </ol>
  )
}
