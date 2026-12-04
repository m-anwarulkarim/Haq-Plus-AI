import { headers } from "next/headers"

import { ErrorState } from "@/components/shared/error-state"
import { PageHeader } from "@/components/shared/page-header"
import { getTenant } from "@/features/auth/api/get-tenant"
import { EmbedSnippet } from "@/features/widget/components/embed-snippet"
import { messageOrRethrow } from "@/lib/api-server"
import { env } from "@/lib/env"
import type { Tenant } from "@/features/auth/types"

async function currentOrigin(): Promise<string> {
  const requestHeaders = await headers()
  const host = requestHeaders.get("x-forwarded-host") ?? requestHeaders.get("host") ?? "localhost:3000"
  const protocol = requestHeaders.get("x-forwarded-proto") ?? (host.startsWith("localhost") ? "http" : "https")
  return `${protocol}://${host}`
}

export default async function WidgetPage() {
  let tenant: Tenant
  try {
    tenant = await getTenant()
  } catch (error) {
    return <ErrorState description={messageOrRethrow(error)} />
  }

  return (
    <>
      <PageHeader
        title="Chat widget"
        description="Add the shopping assistant to your website so customers can order and search by photo."
      />
      {tenant.public_key ? (
        <EmbedSnippet
          widgetUrl={`${await currentOrigin()}/widget.js`}
          apiUrl={env.apiUrl}
          publicKey={tenant.public_key}
        />
      ) : (
        <ErrorState description="This account has no active public key. Create a new key to use the widget." />
      )}
    </>
  )
}
