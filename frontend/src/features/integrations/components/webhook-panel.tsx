"use client"

import { useState } from "react"
import { KeyRound, Trash2 } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Switch } from "@/components/ui/switch"
import { CredentialField } from "@/features/admin/shared/components/credential-field"
import { ToneBadge } from "@/features/admin/shared/components/status-badges"
import {
  deleteWebhookAction,
  rotateWebhookSecretAction,
  setWebhookEnabledAction,
} from "@/features/integrations/actions/integration-actions"
import { ConfirmDialog } from "@/features/integrations/components/confirm-dialog"
import { useOutcome } from "@/features/integrations/components/use-outcome"
import { WebhookSecretDialog } from "@/features/integrations/components/webhook-secret-dialog"
import type { IntegrationScope, WebhookStatus } from "@/features/integrations/types"
import { env } from "@/lib/env"
import { formatDateTime } from "@/lib/format"

type WebhookPanelProps = {
  scope: IntegrationScope
  status: WebhookStatus
}

type Confirming = "rotate" | "delete" | null

function endpointUrl(path: string | null): string | null {
  return path ? `${env.apiUrl.replace(/\/$/, "")}${path}` : null
}

export function WebhookPanel({ scope, status }: WebhookPanelProps) {
  const { pending, run } = useOutcome()
  const [secret, setSecret] = useState<string | null>(null)
  const [confirming, setConfirming] = useState<Confirming>(null)
  const url = endpointUrl(status.url)

  function rotate() {
    run(
      () => rotateWebhookSecretAction(scope),
      (outcome) => {
        setConfirming(null)
        if (outcome.ok) setSecret(outcome.data.secret)
      },
    )
  }

  function remove() {
    run(() => deleteWebhookAction(scope), () => setConfirming(null))
  }

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Switch
            id="webhook-enabled"
            checked={status.enabled}
            disabled={pending || !status.has_secret}
            aria-label="Webhook enabled"
            onCheckedChange={(next) => run(() => setWebhookEnabledAction(scope, next))}
          />
          <label htmlFor="webhook-enabled" className="text-sm font-medium">
            Receive webhook events
          </label>
          <ToneBadge tone={status.enabled ? "green" : "neutral"}>{status.enabled ? "Enabled" : "Disabled"}</ToneBadge>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="outline"
            disabled={pending}
            onClick={() => (status.has_secret ? setConfirming("rotate") : rotate())}
          >
            <KeyRound aria-hidden />
            {status.has_secret ? "Rotate secret" : "Create secret and enable"}
          </Button>
          {status.has_secret ? (
            <Button type="button" variant="destructive" disabled={pending} onClick={() => setConfirming("delete")}>
              <Trash2 aria-hidden />
              Remove secret
            </Button>
          ) : null}
        </div>
      </div>

      {!status.has_secret ? (
        <p className="text-sm text-muted-foreground">
          No signing secret yet. Creating one enables the webhook and shows the secret exactly once.
        </p>
      ) : null}
      {url ? <CredentialField label="Endpoint URL (POST)" value={url} /> : null}

      <dl className="grid gap-3 sm:grid-cols-3">
        <div className="rounded-md border bg-card p-3">
          <dt className="text-xs text-muted-foreground">Events in the last 24 hours</dt>
          <dd className="text-xl font-semibold tabular-nums">{status.events_last_24h}</dd>
        </div>
        <div className="rounded-md border bg-card p-3">
          <dt className="text-xs text-muted-foreground">Last event</dt>
          <dd className="text-sm font-medium">{status.last_event_at ? formatDateTime(status.last_event_at) : "None yet"}</dd>
        </div>
        <div className="rounded-md border bg-card p-3">
          <dt className="text-xs text-muted-foreground">Signing secret</dt>
          <dd className="text-sm font-medium">{status.has_secret ? "Set (hidden)" : "Not set"}</dd>
        </div>
      </dl>

      <ConfirmDialog
        open={confirming === "rotate"}
        onOpenChange={(open) => !open && setConfirming(null)}
        title="Rotate the signing secret?"
        description="A new secret is created and shown once. The current secret stops working immediately, so update your store before it sends the next event."
        confirmLabel="Rotate secret"
        pending={pending}
        onConfirm={rotate}
      />
      <ConfirmDialog
        open={confirming === "delete"}
        onOpenChange={(open) => !open && setConfirming(null)}
        title="Remove the signing secret?"
        description="The webhook is disabled and the secret is forgotten. Your store's requests will be rejected until you create a new secret."
        confirmLabel="Remove secret"
        pending={pending}
        onConfirm={remove}
      />
      <WebhookSecretDialog secret={secret} onClose={() => setSecret(null)} />
    </div>
  )
}
