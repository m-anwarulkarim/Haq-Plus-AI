import "server-only"

import { adminApi } from "@/lib/admin-api"
import { requireUuid } from "@/lib/uuid"
import type { ApiKey } from "@/features/admin/keys/types"

export function listKeys(tenantId: string): Promise<ApiKey[]> {
  return adminApi<ApiKey[]>(`/admin/tenants/${requireUuid(tenantId)}/keys`)
}
