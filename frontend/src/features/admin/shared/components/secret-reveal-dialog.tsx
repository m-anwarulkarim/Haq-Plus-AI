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
import { CopyButton } from "@/features/admin/shared/components/copy-button"
import { CredentialField } from "@/features/admin/shared/components/credential-field"
import type { RevealedSecret } from "@/features/admin/shared/action-result"

type SecretRevealDialogProps = {
  secret: RevealedSecret | null
  onClose: () => void
}

/** One-time reveal of a freshly issued credential. Closing it discards the value. */
export function SecretRevealDialog({ secret, onClose }: SecretRevealDialogProps) {
  return (
    <Dialog open={secret !== null} onOpenChange={(open) => (open ? undefined : onClose())}>
      <DialogContent className="sm:max-w-lg">
        {secret ? (
          <>
            <DialogHeader>
              <DialogTitle>{secret.title}</DialogTitle>
              <DialogDescription>{secret.description}</DialogDescription>
            </DialogHeader>
            <Alert variant="destructive">
              <AlertTriangle aria-hidden />
              <AlertTitle>Shown once</AlertTitle>
              <AlertDescription>
                Copy the secret key now. It cannot be retrieved again; if it is lost, rotate the key.
              </AlertDescription>
            </Alert>
            {secret.publicKey ? (
              <CredentialField label="Public key" value={secret.publicKey} />
            ) : null}
            <CredentialField label="Secret key" value={secret.secretKey} />
            <DialogFooter>
              <CopyButton value={secret.secretKey} label="secret key" variant="outline" />
              <Button type="button" onClick={onClose}>
                I have saved it
              </Button>
            </DialogFooter>
          </>
        ) : null}
      </DialogContent>
    </Dialog>
  )
}
