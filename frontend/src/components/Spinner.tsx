// Decorative: the text next to it says what is happening. Stops turning under prefers-reduced-motion (see index.css).
export default function Spinner({ className = 'h-6 w-6' }: { className?: string }) {
  return <span aria-hidden className={`inline-block shrink-0 animate-spin rounded-full border-4 border-current border-t-transparent ${className}`} />
}
