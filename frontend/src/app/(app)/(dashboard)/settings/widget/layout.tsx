import type { ReactNode } from "react"

import { PageHeader } from "@/components/shared/page-header"
import { WidgetSubnav } from "@/features/widget/components/widget-subnav"

export default function WidgetLayout({ children }: { children: ReactNode }) {
  return (
    <>
      <PageHeader
        title="Chat widget"
        description="Add the shopping assistant to your website and make it look like your brand."
      />
      <WidgetSubnav basePath="/settings/widget" />
      {children}
    </>
  )
}
