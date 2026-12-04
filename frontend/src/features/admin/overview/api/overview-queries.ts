import "server-only"

import { adminApi } from "@/lib/admin-api"
import type { Overview } from "@/features/admin/overview/types"

export function getOverview(): Promise<Overview> {
  return adminApi<Overview>("/admin/overview")
}
