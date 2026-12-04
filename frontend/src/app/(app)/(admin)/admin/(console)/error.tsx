"use client"

import { ErrorState } from "@/components/shared/error-state"
import { Button } from "@/components/ui/button"

export default function AdminError({ unstable_retry }: { unstable_retry: () => void }) {
  return (
    <ErrorState
      title="This page could not be loaded"
      description="The admin API did not respond as expected. Check the system page, then try again."
    >
      <Button variant="outline" size="sm" onClick={unstable_retry}>
        Try again
      </Button>
    </ErrorState>
  )
}
