import { PageHeader } from "@/components/shared/page-header"
import { IntegrationGuide } from "@/features/guide/components/integration-guide"

type Props = {
  searchParams: Promise<{ page?: string }>
}

export default async function GuidePage({ searchParams }: Props) {
  const { page } = await searchParams
  return (
    <>
      <PageHeader
        title="Platform & API Documentation"
        description="Step-by-step developer guides for Catalog Sync, AI Chat Orders, Webhooks, Live Voice Calling, and Web Push."
      />
      <IntegrationGuide pageSlug={page} basePath="/settings/guide" isAdmin={false} />
    </>
  )
}
