export type AuditEntry = {
  id: string
  created_at: string
  actor: string
  action: string
  entity_type: string
  entity_id: string | null
  tenant_id: string | null
  tenant_name: string | null
  summary: string
  details: Record<string, unknown> | null
}

export const AUDIT_ENTITY_TYPES = ["tenant", "api_key", "integration", "product", "order", "conversation"] as const

export const AUDIT_ACTIONS = [
  "tenant.create",
  "tenant.update",
  "tenant.suspend",
  "tenant.activate",
  "tenant.delete",
  "key.create",
  "key.update",
  "key.rotate",
  "key.revoke",
  "key.activate",
  "key.delete",
  "integration.save",
  "integration.sync",
  "integration.delete",
  "product.create",
  "product.update",
  "product.delete",
  "order.update",
  "order.delete",
  "conversation.delete",
] as const
