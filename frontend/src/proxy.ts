import { NextResponse, type NextRequest } from "next/server"

const SESSION_COOKIE = "haqplus_sk"
const TENANT_COOKIE = "haqplus_tenant"
const ADMIN_COOKIE = "haqplus_admin"

const PUBLIC_PATHS = new Set([
  // Public marketing landing page (English and Bangla) and its metadata files.
  "/",
  "/bn",
  "/sitemap.xml",
  "/robots.txt",
  "/login",
  "/session-expired",
  "/admin/login",
  "/admin/session-expired",
])

/** Absolute redirect built from the public Host header (request.url exposes 0.0.0.0 in Docker). */
function redirectTo(request: NextRequest, location: string): NextResponse {
  const host = request.headers.get("x-forwarded-host") ?? request.headers.get("host")
  const proto = request.headers.get("x-forwarded-proto") ?? request.nextUrl.protocol.replace(":", "")
  const base = host ? `${proto}://${host}` : request.url
  return NextResponse.redirect(new URL(location, base))
}

export function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl
  if (PUBLIC_PATHS.has(pathname)) return NextResponse.next()

  // /login routes the user to the right place for the current access mode.
  if (pathname === "/admin" || pathname.startsWith("/admin/")) {
    return request.cookies.has(ADMIN_COOKIE) ? NextResponse.next() : redirectTo(request, "/login")
  }

  const hasTenantSession =
    request.cookies.has(SESSION_COOKIE) || request.cookies.has(TENANT_COOKIE)
  return hasTenantSession ? NextResponse.next() : redirectTo(request, "/login")
}

export const config = {
  // Skip Next internals and the public static assets.
  matcher: ["/((?!_next/|favicon\.ico|widget\.js).*)"],
}
