import type { Config } from '../api'

export default function DemoBanner({ config }: { config: Config | null }) {
  if (!config?.demo_mode) return null

  const lines = [
    config.stt === 'mock' && 'Speech recognition: key not set (demo transcripts)',
    config.tts === 'mock' && 'Voice replies: key not set (browser voice)',
    config.llm === 'rule-based' && 'AI understanding: key not set (rule-based)',
  ].filter(Boolean)

  return (
    <div role="status" className="w-full bg-yellow-300 px-4 py-3 text-black">
      <p className="text-base font-bold">DEMO MODE – speech/AI keys not set</p>
      {lines.map((line) => (
        <p key={String(line)} className="text-sm">
          {line}
        </p>
      ))}
    </div>
  )
}
