import "server-only"

import { adminApi } from "@/lib/admin-api"
import type { SystemInfo } from "@/features/admin/system/types"

export function getSystemInfo(): Promise<SystemInfo> {
  return adminApi<SystemInfo>("/admin/system")
}
