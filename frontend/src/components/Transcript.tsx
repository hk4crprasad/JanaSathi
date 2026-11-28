import { STR, toLang } from '../strings'

export interface Line {
  you: string
  bot: string
}

export default function Transcript({ lines, language, className }: { lines: Line[]; language: string | null; className: string }) {
  const ui = toLang(language)
  return (
    <details lang={ui} className={`w-full rounded-xl border-2 border-stone-500 bg-white px-3 ${className}`}>
      <summary className="flex min-h-14 cursor-pointer items-center text-lg font-semibold">{STR.showSaid[ui]}</summary>
      {lines.length === 0 ? (
        <p className="pb-3 text-lg">{STR.nothingYet[ui]}</p>
      ) : (
        <ul className="flex flex-col gap-3 pb-3">
          {lines.map((l, i) => (
            <li key={i} className="text-lg">
              <p>
                <b>{STR.you[ui]}:</b> {l.you || STR.noSpeech[ui]}
              </p>
              <p>
                <b>JanaSathi:</b> {l.bot}
              </p>
            </li>
          ))}
        </ul>
      )}
    </details>
  )
}
