import { ExternalLink } from "lucide-react"

type TrackingLinkProps = { number: string | null; url: string | null }

export function TrackingLink({ number, url }: TrackingLinkProps) {
  if (!number && !url) return <span className="text-muted-foreground">-</span>
  const label = number ?? "Track"
  if (url && /^https?:\/\//i.test(url)) {
    return (
      <a href={url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 font-mono text-xs underline underline-offset-4">
        {label}
        <ExternalLink className="size-3" aria-hidden />
      </a>
    )
  }
  return <span className="font-mono text-xs">{label}</span>
}
