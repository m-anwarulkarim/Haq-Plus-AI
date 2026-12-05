import "server-only"

import { adminApi } from "@/lib/admin-api"
import { apiServer } from "@/lib/api-server"
import type { HttpMethod } from "@/lib/http"
import { requireUuid } from "@/lib/uuid"
import type { WidgetScope, WidgetSettingsIn, WidgetSettingsOut } from "@/features/widget/types"

function widgetPath(scope: WidgetScope): string {
  return scope.kind === "tenant" ? "/widget/settings" : `/admin/tenants/${requireUuid(scope.tenantId)}/widget`
}

function call<T>(scope: WidgetScope, method: HttpMethod, body?: unknown): Promise<T> {
  const path = widgetPath(scope)
  return scope.kind === "tenant"
    ? apiServer<T>(path, { method, body })
    : adminApi<T>(path, { method, body, notFoundOn404: true })
}

export function getWidgetSettings(scope: WidgetScope): Promise<WidgetSettingsOut> {
  return call<WidgetSettingsOut>(scope, "GET")
}

export function putWidgetSettings(scope: WidgetScope, body: WidgetSettingsIn): Promise<WidgetSettingsOut> {
  return call<WidgetSettingsOut>(scope, "PUT", body)
}
