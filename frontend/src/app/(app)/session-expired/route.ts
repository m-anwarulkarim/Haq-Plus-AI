import { NextResponse, type NextRequest } from "next/server"

import { SESSION_COOKIE, TENANT_COOKIE } from "@/lib/session"

/** Clears rejected/stale tenant credentials, then sends the user to /login. */
export function GET(request: NextRequest) {
  // Other sites must not be able to log a user out by embedding this URL.
  if (request.headers.get("sec-fetch-site") === "cross-site") {
    return new NextResponse(null, { status: 403 })
  }
  // Relative Location keeps the public host (request.url exposes 0.0.0.0 in Docker).
  const response = new NextResponse(null, {
    status: 307,
    headers: { Location: "/login?expired=1" },
  })
  response.cookies.delete(SESSION_COOKIE)
  response.cookies.delete(TENANT_COOKIE)
  return response
}
