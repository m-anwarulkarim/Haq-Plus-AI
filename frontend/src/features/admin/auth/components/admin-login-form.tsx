"use client"

import { useActionState, useState } from "react"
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

export function AdminLoginForm({
  expired,
  demoEmail,
}: {
  expired: boolean
  demoEmail?: string | null
}) {
  const [mode, setMode] = useState<"demo" | "secret">(demoEmail ? "demo" : "secret")
  const [state, formAction, pending] = useActionState(adminLoginAction, INITIAL_STATE)
  const message = state.error ?? (expired ? "Your admin session ended. Please sign in again." : null)

  return (
    <form action={formAction} className="flex flex-col gap-4" noValidate>
      <input type="hidden" name="mode" value={mode} />

      {demoEmail ? (
        <div className="grid grid-cols-2 gap-2 rounded-lg bg-muted p-1">
          <Button
            type="button"
            size="sm"
            variant={mode === "demo" ? "default" : "ghost"}
            onClick={() => setMode("demo")}
          >
            Gmail & Password
          </Button>
          <Button
            type="button"
            size="sm"
            variant={mode === "secret" ? "default" : "ghost"}
            onClick={() => setMode("secret")}
          >
            Admin Secret
          </Button>
        </div>
      ) : null}

      {message ? (
        <Alert variant={state.error ? "destructive" : "default"} role="alert">
          <AlertDescription>{message}</AlertDescription>
        </Alert>
      ) : null}

      {mode === "demo" ? (
        <>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="admin-email">Gmail</Label>
            <Input
              id="admin-email"
              name="email"
              type="email"
              defaultValue={demoEmail ?? ""}
              autoComplete="email"
              placeholder="haqplus.demo@gmail.com"
              required
            />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="admin-password">Password</Label>
            <Input
              id="admin-password"
              name="password"
              type="password"
              autoComplete="current-password"
              placeholder="Enter demo password"
              required
            />
          </div>
        </>
      ) : (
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
      )}

      <Button type="submit" disabled={pending}>
        {pending ? <Loader2 className="animate-spin" aria-hidden /> : null}
        {pending ? "Signing in..." : "Sign in as platform admin"}
      </Button>
    </form>
  )
}
