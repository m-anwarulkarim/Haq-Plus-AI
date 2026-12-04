import { ImportForm } from "@/features/integrations/components/import-form"
import { SectionHeading } from "@/features/integrations/components/section-heading"
import type { IntegrationScope } from "@/features/integrations/types"

export function ImportSection({ scope }: { scope: IntegrationScope }) {
  return (
    <div className="flex flex-col gap-5">
      <SectionHeading
        title="File import"
        description="No API? Upload a CSV, JSON or XML product file. It is read with the same mapping as a sync (the saved mapping, or the defaults)."
      />
      <ImportForm scope={scope} />
    </div>
  )
}
