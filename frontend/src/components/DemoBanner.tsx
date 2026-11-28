import type { Config } from '../api'

export default function DemoBanner({ config }: { config: Config | null }) {
  if (!config?.demo_mode) return null

  const lines = [
    config.stt === 'mock' && 'Speech recognition: key not set (demo transcripts)',
    config.tts === 'mock' && 'Voice replies: key not set (browser voice)',
    config.llm === 'rule-based' && 'AI understanding: key not set (rule-based)',
  ].filter(Boolean)

  return (
    <div role="status" lang="en" className="w-full bg-yellow-300 text-black">
    <details className="page-width">
      <summary className="flex min-h-14 cursor-pointer flex-col justify-center py-1">
        <span className="text-sm font-bold">DEMO MODE – speech/AI keys not set</span>
        <span lang="or" className="text-sm">
          ଡେମୋ ମୋଡ୍ – ସ୍ପିଚ୍/AI କି ସେଟ୍ ହୋଇନାହିଁ
        </span>
      </summary>
      <div className="pb-2">
        {lines.map((line) => (
          <p key={String(line)} className="text-sm">
            {line}
          </p>
        ))}
      </div>
    </details>
    </div>
  )
}
