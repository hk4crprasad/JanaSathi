const BTN = 'min-h-14 w-full rounded-xl bg-blue-800 px-4 py-3 text-xl font-bold text-white disabled:opacity-50'

interface Props {
  demo: boolean // demo mode: show the buttons openly, otherwise tuck them under a summary
  disabled?: boolean
  onSample: (sample: 'or' | 'hinglish') => void
}

export default function SampleButtons({ demo, disabled, onSample }: Props) {
  const buttons = (
    <div className="flex w-full flex-col gap-3 pt-2">
      <p className="text-base text-stone-700">Each press plays the next line of the scripted conversation.</p>
      <button type="button" disabled={disabled} onClick={() => onSample('or')} className={BTN}>
        ▶ Play Odia sample
      </button>
      <button type="button" disabled={disabled} onClick={() => onSample('hinglish')} className={BTN}>
        ▶ Play Hinglish sample
      </button>
    </div>
  )
  if (demo) return buttons
  return (
    <details className="w-full">
      <summary className="flex min-h-14 cursor-pointer items-center text-lg font-semibold">Try a sample</summary>
      {buttons}
    </details>
  )
}
