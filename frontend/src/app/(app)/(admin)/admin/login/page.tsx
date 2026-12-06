import type { Metadata } from "next"
import Link from "next/link"
import { redirect } from "next/navigation"
import { ShieldCheck } from "lucide-react"

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { AdminLoginForm } from "@/features/admin/auth/components/admin-login-form"
import { isOpenAccess } from "@/lib/access"
import { getDemoEmailHint } from "@/lib/demo-auth"

export const metadata: Metadata = { title: "Platform admin sign in | HaqPlus AI" }

export default async function AdminLoginPage({ searchParams }: PageProps<"/admin/login">) {
  if (await isOpenAccess()) redirect("/login")
  const { expired } = await searchParams
  const demoEmail = getDemoEmailHint()

  return (
    <main className="flex min-h-svh items-center justify-center bg-slate-950 p-6">
      <Card className="w-full max-w-md">
        <CardHeader>
          <span className="mb-2 flex size-10 items-center justify-center rounded-lg bg-slate-900 text-sky-300">
            <ShieldCheck className="size-5" aria-hidden />
          </span>
          <CardTitle className="text-xl">Platform admin</CardTitle>
          <CardDescription>Sign in to manage tenants and the whole platform.</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <AdminLoginForm expired={expired === "1"} demoEmail={demoEmail} />
          <Link
            href="/login"
            className="text-center text-sm text-muted-foreground underline-offset-4 hover:underline"
          >
            Tenant sign in
          </Link>
        </CardContent>
      </Card>
    </main>
  )
}
