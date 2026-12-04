"use client"

import { useActionState } from "react"
import { Loader2 } from "lucide-react"

import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  adminLoginAction,
  type AdminLoginState,
} from "@/features/admin/auth/actions/admin-auth-actions"

const INITIAL_STATE: AdminLoginState = {}

export function AdminLoginForm({ expired }: { expired: boolean }) {
  const [state, formAction, pending] = useActionState(adminLoginAction, INITIAL_STATE)
  const message = state.error ?? (expired ? "Your admin session ended. Please sign in again." : null)

  return (
    <form action={formAction} className="flex flex-col gap-4" noValidate>
      {message ? (
        <Alert variant={state.error ? "destructive" : "default"} role="alert">
          <AlertDescription>{message}</AlertDescription>
        </Alert>
      ) : null}
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="secret">Admin secret</Label>
        <Input
          id="secret"
          name="secret"
          type="password"
          autoComplete="off"
          spellCheck={false}
          aria-invalid={Boolean(state.error)}
          required
        />
        <p className="text-xs text-muted-foreground">
          The ADMIN_SECRET configured on the server. It stays in an httpOnly cookie and never
          reaches browser scripts.
        </p>
      </div>
      <Button type="submit" disabled={pending}>
        {pending ? <Loader2 className="animate-spin" aria-hidden /> : null}
        {pending ? "Signing in..." : "Sign in as platform admin"}
      </Button>
    </form>
  )
}
