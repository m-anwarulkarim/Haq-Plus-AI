import type { Metadata } from "next"
import Link from "next/link"

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { AccessChooser } from "@/features/auth/components/access-chooser"
import { LoginForm } from "@/features/auth/components/login-form"
import { getOpenTenants, isOpenAccess } from "@/lib/access"
import { getDemoEmailHint } from "@/lib/demo-auth"

export const metadata: Metadata = { title: "Sign in | HaqPlus AI" }

export default async function LoginPage({ searchParams }: PageProps<"/login">) {
  const { expired } = await searchParams
  const openAccess = await isOpenAccess()
  const demoEmail = getDemoEmailHint()

  if (openAccess) {
    const tenants = await getOpenTenants()
    return (
      <main className="mx-auto flex min-h-svh w-full max-w-xl flex-col justify-center gap-6 p-6">
        <div className="flex flex-col gap-1">
          <h1 className="text-2xl font-semibold tracking-tight">Choose where to go</h1>
          <p className="text-sm text-muted-foreground">
            Open access is on: no password is needed. Pick the admin dashboard or a tenant account.
          </p>
        </div>
        <AccessChooser tenants={tenants} />
      </main>
    )
  }

  return (
    <main className="flex min-h-svh items-center justify-center p-6">
      <Card className="w-full max-w-md">
        <CardHeader>
          <CardTitle className="text-xl">Sign in to HaqPlus AI</CardTitle>
          <CardDescription>
            {demoEmail
              ? "Sign in with your demo Gmail & password or your tenant secret key."
              : "Paste your tenant secret key to open your dashboard."}
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <LoginForm expired={expired === "1"} demoEmail={demoEmail} />
          <Link
            href="/admin/login"
            className="text-center text-sm text-muted-foreground underline-offset-4 hover:underline"
          >
            Platform admin sign in
          </Link>
        </CardContent>
      </Card>
    </main>
  )
}
