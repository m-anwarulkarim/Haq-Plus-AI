import "server-only"

import { callIntegration, callProducts } from "@/features/integrations/api/scope"
import { buildQuery } from "@/lib/search-params"
import type {
  IndexStatus,
  Integration,
  IntegrationScope,
  SyncRun,
  WebhookEvent,
  WebhookStatus,
} from "@/features/integrations/types"

export const SYNC_RUN_LIMIT = 50
export const WEBHOOK_EVENT_LIMIT = 50

export function getIntegration(scope: IntegrationScope = { kind: "tenant" }): Promise<Integration | null> {
  return callIntegration<Integration | null>(scope, "")
}

export function getSyncRuns(scope: IntegrationScope, kind: string | undefined): Promise<SyncRun[]> {
  return callIntegration<SyncRun[]>(scope, `/sync-runs${buildQuery({ limit: SYNC_RUN_LIMIT, kind })}`)
}

export function getWebhookStatus(scope: IntegrationScope): Promise<WebhookStatus> {
  return callIntegration<WebhookStatus>(scope, "/webhook")
}

export function getWebhookEvents(scope: IntegrationScope): Promise<WebhookEvent[]> {
  return callIntegration<WebhookEvent[]>(scope, `/webhook/events${buildQuery({ limit: WEBHOOK_EVENT_LIMIT })}`)
}

export function getIndexStatus(scope: IntegrationScope): Promise<IndexStatus> {
  return callProducts<IndexStatus>(scope, "/index-status")
}
