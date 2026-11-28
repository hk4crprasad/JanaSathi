export interface Line {
  you: string
  bot: string
}

export default function Transcript({ lines }: { lines: Line[] }) {
  return (
    <details className="w-full rounded-xl border-2 border-stone-300 bg-white px-3">
      <summary className="flex min-h-14 cursor-pointer items-center text-lg font-semibold">Show what I said</summary>
      {lines.length === 0 ? (
        <p className="pb-3 text-base">Nothing yet.</p>
      ) : (
        <ul className="flex flex-col gap-3 pb-3">
          {lines.map((l, i) => (
            <li key={i} className="text-lg">
              <p>
                <b>You:</b> {l.you || '(no speech)'}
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
