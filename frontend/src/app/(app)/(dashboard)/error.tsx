"use client"

import { ErrorState } from "@/components/shared/error-state"
import { Button } from "@/components/ui/button"

export default function DashboardError({ unstable_retry }: { unstable_retry: () => void }) {
  return (
    <ErrorState description="We could not load this page. Please try again.">
      <Button variant="outline" size="sm" onClick={unstable_retry}>
        Try again
      </Button>
    </ErrorState>
  )
}
