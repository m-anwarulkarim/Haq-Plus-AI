import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"

type EmbedSnippetProps = {
  widgetUrl: string
  apiUrl: string
  publicKey: string
}

export function EmbedSnippet({ widgetUrl, apiUrl, publicKey }: EmbedSnippetProps) {
  const snippet = [
    "<script",
    `  src="${widgetUrl}"`,
    `  data-public-key="${publicKey}"`,
    `  data-api-url="${apiUrl}"`,
    "  defer></script>",
  ].join("\n")

  return (
    <Card>
      <CardHeader>
        <CardTitle>Embed code</CardTitle>
        <CardDescription>
          Paste this once, just before the closing body tag of your website. The public key is
          safe to expose; your secret key never goes here. Colours, texts and position are set on the
          Appearance tab; the widget picks up changes within a minute, no re-install needed.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <pre className="overflow-x-auto rounded-md bg-muted p-4 text-xs leading-relaxed">
          <code>{snippet}</code>
        </pre>
      </CardContent>
    </Card>
  )
}
