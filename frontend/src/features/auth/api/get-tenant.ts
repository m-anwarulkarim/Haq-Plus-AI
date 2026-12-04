import { apiServer } from "@/lib/api-server"
import type { Tenant } from "@/features/auth/types"

export function getTenant(): Promise<Tenant> {
  return apiServer<Tenant>("/me")
}
