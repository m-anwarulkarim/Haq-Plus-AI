"use client"

import { useActionState, useState } from "react"
import { Loader2 } from "lucide-react"

import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { loginAction } from "@/features/auth/actions/auth-actions"
import type { LoginState } from "@/features/auth/types"

const INITIAL_STATE: LoginState = {}

export function LoginForm({
  expired,
  demoEmail,
}: {
  expired: boolean
  demoEmail?: string | null
}) {
  const [mode, setMode] = useState<"demo" | "secret">(demoEmail ? "demo" : "secret")
  const [state, formAction, pending] = useActionState(loginAction, INITIAL_STATE)
  const message = state.error ?? (expired ? "Your session ended. Please sign in again." : null)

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
            Secret Key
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
            <Label htmlFor="store-email">Gmail</Label>
            <Input
              id="store-email"
              name="email"
              type="email"
              defaultValue={demoEmail ?? ""}
              autoComplete="email"
              placeholder="haqplus.demo@gmail.com"
              required
            />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="store-password">Password</Label>
            <Input
              id="store-password"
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
          <Label htmlFor="secretKey">Secret key</Label>
          <Input
            id="secretKey"
            name="secretKey"
            type="password"
            autoComplete="off"
            spellCheck={false}
            placeholder="sk_..."
            aria-invalid={Boolean(state.error)}
            required
          />
          <p className="text-xs text-muted-foreground">
            Shown once when your tenant was created. It stays on the server and is
            never exposed to the browser.
          </p>
        </div>
      )}

      <Button type="submit" disabled={pending}>
        {pending ? <Loader2 className="animate-spin" aria-hidden /> : null}
        {pending ? "Signing in..." : "Sign in"}
      </Button>
    </form>
  )
}
