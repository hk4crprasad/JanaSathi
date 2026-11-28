import { useState } from 'react'
import type { MouseEvent } from 'react'
import type { Complaint, Route } from '../api'
import { STR, toLang } from '../strings'
import type { Lang } from '../strings'
import Spinner from './Spinner'

const BUTTON = 'flex min-h-14 w-full items-center justify-center rounded-xl px-4 text-xl font-bold'

// fetch -> blob -> download so the button can show it is working; the plain link still works if this fails
function PdfButton({ url, ui, onError, className }: { url: string; ui: Lang; onError: (code: string) => void; className: string }) {
  const [busy, setBusy] = useState(false)
  const download = async (e: MouseEvent) => {
    e.preventDefault()
    if (busy) return
    setBusy(true)
    try {
      const res = await fetch(url)
      if (!res.ok) throw new Error(`PDF ${res.status}`)
      const href = URL.createObjectURL(await res.blob())
      const a = document.createElement('a')
      a.href = href
      a.download = 'janasathi-complaint.pdf'
      a.click()
      setTimeout(() => URL.revokeObjectURL(href), 10_000)
    } catch {
      onError(navigator.onLine ? 'SERVER' : 'OFFLINE')
    } finally {
      setBusy(false)
    }
  }
  return (
    <a
      href={url}
      download
      onClick={download}
      aria-busy={busy}
      aria-disabled={busy}
      lang={ui}
      className={`${BUTTON} ${className} gap-3 bg-green-800 text-white ${busy ? 'opacity-80' : ''}`}
    >
      {busy && <Spinner />}
      {busy ? STR.pdfBusy[ui] : STR.downloadPdf[ui]}
    </a>
  )
}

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
      <h2 lang={ui} className="mb-2 text-lg font-bold">
        {title}
      </h2>
      <p lang={lang} className="whitespace-pre-wrap text-xl">
        {text}
      </p>
      <button type="button" lang={ui} onClick={copy} className={`${BUTTON} mt-3 bg-green-800 text-white`}>
        {status === 'copied' ? STR.copied[ui] : status === 'failed' ? STR.copyFailed[ui] : STR.copy[ui]}
      </button>
    </section>
  )
}

function RouteCard({ route, ui }: { route: Route; ui: Lang }) {
  const odia = ui === 'or'
  return (
    <li className="w-full rounded-2xl border-2 border-stone-500 bg-white p-4">
      <h3 lang={odia ? 'or' : 'en'} className="text-xl font-bold">
        {odia ? route.name_or || route.name : route.name}
      </h3>
      <p lang={odia ? 'or' : 'en'} className="mt-1 text-lg">
        {odia ? route.how_or || route.how : route.how}
      </p>
      <a href={route.url} target="_blank" rel="noopener" lang={ui} className={`${BUTTON} mt-3 border-2 border-green-800 text-green-900`}>
        {STR.open[ui]}
      </a>
      <a
        href={route.source_url}
        target="_blank"
        rel="noopener"
        lang={ui}
        className="mt-1 inline-flex min-h-14 items-center text-lg text-stone-700 underline"
      >
        {STR.source[ui]}
      </a>
    </li>
  )
}

interface Props {
  complaint: Complaint
  language: string | null
}

// The pieces carry `order-*` classes: App places them in its two desktop columns, and on a phone they fall back into one column in this order.
export function ComplaintLetters({ complaint, language }: Props) {
  const ui = toLang(language)
  return (
    <div className="order-8 flex w-full flex-col gap-4">
      <Card title={STR.letterOr[ui]} lang="or" text={complaint.text_or} ui={ui} />
      <Card title={STR.letterEn[ui]} lang="en" text={complaint.text_en} ui={ui} />
    </div>
  )
}

export function ComplaintActions({ complaint, language, onError }: Props & { onError: (code: string) => void }) {
  const ui = toLang(language)
  const routes = complaint.routes ?? []
  return (
    <>
      <p role="note" lang={ui} className="order-6 w-full rounded-xl border-2 border-amber-700 bg-amber-100 p-3 text-lg font-bold text-amber-950">
        {STR.notSubmitted[ui]}
      </p>
      <PdfButton url={complaint.pdf_url} ui={ui} onError={onError} className="order-7" />
      <section lang={ui} className="order-9 flex w-full flex-col gap-3">
        <h2 className="text-lg font-bold">{STR.whereToSubmit[ui]}</h2>
        {routes.length === 0 ? (
          <p className="text-lg">{STR.routesPending[ui]}</p>
        ) : (
          <ul className="flex flex-col gap-3">
            {routes.map((r) => (
              <RouteCard key={r.id} route={r} ui={ui} />
            ))}
          </ul>
        )}
      </section>
    </>
  )
}
