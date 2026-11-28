import { useState } from 'react'
import type { Complaint, Route } from '../api'
import { STR, toLang } from '../strings'
import type { Lang } from '../strings'

const BUTTON = 'flex min-h-14 w-full items-center justify-center rounded-xl px-4 text-xl font-bold'

function Card({ title, lang, text, ui }: { title: string; lang: string; text: string; ui: Lang }) {
  const [status, setStatus] = useState<'idle' | 'copied' | 'failed'>('idle')
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text)
      setStatus('copied')
    } catch {
      setStatus('failed') // clipboard needs https; the text above can still be selected by hand
    }
  }
  return (
    <section className="w-full rounded-2xl border-2 border-green-800 bg-white p-4">
      <h2 className="mb-2 text-lg font-bold">{title}</h2>
      <p lang={lang} className="whitespace-pre-wrap text-xl leading-relaxed">
        {text}
      </p>
      <button type="button" onClick={copy} className={`${BUTTON} mt-3 bg-green-800 text-white`}>
        {status === 'copied' ? STR.copied[ui] : status === 'failed' ? STR.copyFailed[ui] : STR.copy[ui]}
      </button>
    </section>
  )
}

function RouteCard({ route, ui }: { route: Route; ui: Lang }) {
  const odia = ui === 'or'
  return (
    <li className="w-full rounded-2xl border-2 border-stone-400 bg-white p-4">
      <h3 lang={odia ? 'or' : 'en'} className="text-xl font-bold">
        {odia ? route.name_or || route.name : route.name}
      </h3>
      <p lang={odia ? 'or' : 'en'} className="mt-1 text-lg leading-snug">
        {odia ? route.how_or || route.how : route.how}
      </p>
      <a href={route.url} target="_blank" rel="noopener" className={`${BUTTON} mt-3 border-2 border-green-800 text-green-900`}>
        {STR.open[ui]}
      </a>
      <a
        href={route.source_url}
        target="_blank"
        rel="noopener"
        className="mt-1 inline-flex min-h-14 items-center text-base text-stone-700 underline"
      >
        {STR.source[ui]}
      </a>
    </li>
  )
}

export default function ComplaintCards({ complaint, language }: { complaint: Complaint; language: string | null }) {
  const ui = toLang(language)
  return (
    <div className="flex w-full flex-col gap-4">
      <p role="note" lang={ui} className="w-full rounded-xl border-2 border-amber-700 bg-amber-100 p-3 text-lg font-bold text-amber-950">
        {STR.notSubmitted[ui]}
      </p>
      <a href={complaint.pdf_url} download className={`${BUTTON} bg-green-800 text-white`}>
        {STR.downloadPdf[ui]}
      </a>
      <Card title={STR.letterOr[ui]} lang="or" text={complaint.text_or} ui={ui} />
      <Card title={STR.letterEn[ui]} lang="en" text={complaint.text_en} ui={ui} />
      <section className="flex w-full flex-col gap-3">
        <h2 className="text-lg font-bold">{STR.whereToSubmit[ui]}</h2>
        {(complaint.routes ?? []).length === 0 ? (
          <p className="text-lg">{STR.routesPending[ui]}</p>
        ) : (
          <ul className="flex flex-col gap-3">
            {(complaint.routes ?? []).map((r) => (
              <RouteCard key={r.id} route={r} ui={ui} />
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}
