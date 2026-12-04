import Link from "next/link"

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { WEBHOOK_EVENTS } from "@/features/integrations/types"

const HEADERS = [
  { name: "X-HaqPlus-Timestamp", value: "Unix time in seconds. Requests more than 5 minutes off our clock are rejected." },
  { name: "X-HaqPlus-Signature", value: "sha256= + hex HMAC-SHA256 of \"<timestamp>.<raw body bytes>\" using your secret." },
  { name: "X-HaqPlus-Event-Id", value: "A unique id per event (up to 200 chars). Re-sending the same id is safe." },
] as const

const NODE_EXAMPLE = `const body = JSON.stringify({ event: "inventory.updated", data: { id: "p-7", stock: 3 } });
const timestamp = String(Math.floor(Date.now() / 1000));
const signature = "sha256=" + crypto.createHmac("sha256", secret)
  .update(\`\${timestamp}.\${body}\`).digest("hex");`

export function WebhookReference({ guideHref }: { guideHref: string }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Signing quick reference</CardTitle>
        <CardDescription>
          POST a JSON body <code>{`{"event": "...", "event_id": "...", "data": ...}`}</code> to the endpoint URL. No API key
          header is needed; the signature authenticates the request. Limits: 1 MB per request, 600 requests per minute.{" "}
          <Link href={guideHref} className="underline underline-offset-4">
            Full guide
          </Link>
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-5">
        <div>
          <h3 className="mb-2 text-sm font-medium">Headers</h3>
          <dl className="flex flex-col gap-2 text-sm">
            {HEADERS.map(({ name, value }) => (
              <div key={name} className="grid gap-1 sm:grid-cols-[14rem_1fr]">
                <dt className="font-mono text-xs font-medium">{name}</dt>
                <dd className="text-muted-foreground">{value}</dd>
              </div>
            ))}
          </dl>
        </div>
        <div>
          <h3 className="mb-2 text-sm font-medium">Supported events</h3>
          <ul className="grid gap-1.5 sm:grid-cols-2">
            {WEBHOOK_EVENTS.map(({ name, note }) => (
              <li key={name} className="text-sm">
                <code className="font-mono text-xs font-medium">{name}</code>
                <span className="text-muted-foreground"> - {note}</span>
              </li>
            ))}
          </ul>
          <p className="mt-2 text-xs text-muted-foreground">Any other event type is acknowledged and ignored.</p>
        </div>
        <div>
          <h3 className="mb-2 text-sm font-medium">Signing example (Node.js)</h3>
          <pre className="overflow-x-auto rounded-md bg-muted/60 p-3 text-xs leading-relaxed">{NODE_EXAMPLE}</pre>
        </div>
      </CardContent>
    </Card>
  )
}
