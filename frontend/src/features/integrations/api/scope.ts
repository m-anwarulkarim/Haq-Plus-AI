import "server-only"

import { adminApi } from "@/lib/admin-api"
import { apiServer } from "@/lib/api-server"
import type { HttpMethod } from "@/lib/http"
import { requireUuid } from "@/lib/uuid"
import type { IntegrationScope } from "@/features/integrations/types"

type CallOptions = { method?: HttpMethod; body?: unknown }

/** `/integrations` for a tenant, `/admin/tenants/{id}/integration` for an admin. */
export function integrationBase(scope: IntegrationScope): string {
  return scope.kind === "tenant"
    ? "/integrations"
    : `/admin/tenants/${requireUuid(scope.tenantId)}/integration`
}

/** `/products` for a tenant, `/admin/tenants/{id}/products` for an admin. */
export function productsBase(scope: IntegrationScope): string {
  return scope.kind === "tenant" ? "/products" : `/admin/tenants/${requireUuid(scope.tenantId)}/products`
}

/** Calls an integration sub-path with the right credentials for the scope. */
export function callIntegration<T>(scope: IntegrationScope, suffix: string, options: CallOptions = {}): Promise<T> {
  return callPath<T>(scope, `${integrationBase(scope)}${suffix}`, options)
}

export function callProducts<T>(scope: IntegrationScope, suffix: string, options: CallOptions = {}): Promise<T> {
  return callPath<T>(scope, `${productsBase(scope)}${suffix}`, options)
}

function callPath<T>(scope: IntegrationScope, path: string, options: CallOptions): Promise<T> {
  return scope.kind === "tenant"
    ? apiServer<T>(path, options)
    : adminApi<T>(path, { ...options, notFoundOn404: true })
}
