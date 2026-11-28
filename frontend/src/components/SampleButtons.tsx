import { STR, toLang } from '../strings'

const BTN = 'min-h-14 w-full rounded-xl bg-blue-800 px-4 py-3 text-xl font-bold text-white disabled:opacity-50'

interface Props {
  demo: boolean // demo mode: show the buttons openly, otherwise tuck them under a summary
  disabled?: boolean
  language: string | null
  className: string
  onSample: (sample: 'or' | 'hinglish') => void
}

export default function SampleButtons({ demo, disabled, language, className, onSample }: Props) {
  const ui = toLang(language)
  const buttons = (
    <div lang={ui} className={`flex w-full flex-col gap-3 pt-2 ${demo ? className : ''}`}>
      <p className="text-lg text-stone-700">{STR.sampleHelp[ui]}</p>
      <button type="button" disabled={disabled} onClick={() => onSample('or')} className={BTN}>
        ▶&#xFE0E; {STR.sampleOdia[ui]}
      </button>
      <button type="button" disabled={disabled} onClick={() => onSample('hinglish')} className={BTN}>
        ▶&#xFE0E; {STR.sampleHinglish[ui]}
      </button>
    </div>
  )
  if (demo) return buttons
  return (
    <details className={`w-full ${className}`}>
      <summary lang={ui} className="flex min-h-14 cursor-pointer items-center text-lg font-semibold">
        {STR.trySample[ui]}
      </summary>
      {buttons}
    </details>
  )
}
