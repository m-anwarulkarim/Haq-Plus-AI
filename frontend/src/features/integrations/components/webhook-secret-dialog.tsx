"use client"

import { AlertTriangle } from "lucide-react"

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { CredentialField } from "@/features/admin/shared/components/credential-field"

type WebhookSecretDialogProps = {
  secret: string | null
  onClose: () => void
}

/** One-time reveal of a freshly created webhook signing secret. Closing discards it. */
export function WebhookSecretDialog({ secret, onClose }: WebhookSecretDialogProps) {
  return (
    <Dialog open={secret !== null} onOpenChange={(open) => (open ? undefined : onClose())}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Webhook signing secret</DialogTitle>
          <DialogDescription>
            Use it as the HMAC key when signing requests to your HaqPlus webhook endpoint.
          </DialogDescription>
        </DialogHeader>
        <Alert variant="destructive">
          <AlertTriangle aria-hidden />
          <AlertTitle>Shown once</AlertTitle>
          <AlertDescription>
            Copy the secret now. It cannot be shown again; if you lose it, rotate to create a new one (the old one stops working).
          </AlertDescription>
        </Alert>
        {secret ? <CredentialField label="Signing secret" value={secret} /> : null}
        <DialogFooter>
          <Button type="button" onClick={onClose}>
            I have saved it
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
