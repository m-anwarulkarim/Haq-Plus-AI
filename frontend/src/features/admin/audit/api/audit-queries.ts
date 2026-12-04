import "server-only"

import { adminApi } from "@/lib/admin-api"
import { buildQuery } from "@/lib/search-params"
import type { AuditEntry } from "@/features/admin/audit/types"
import { DEFAULT_PAGE_SIZE, type Page } from "@/features/admin/shared/types"

type AuditQuery = {
  tenantId?: string
  entityType?: string
  action?: string
  page: number
}

export function listAudit({ tenantId, entityType, action, page }: AuditQuery): Promise<Page<AuditEntry>> {
  return adminApi(
    `/admin/audit${buildQuery({ tenant_id: tenantId, entity_type: entityType, action, page, page_size: DEFAULT_PAGE_SIZE })}`,
  )
}
