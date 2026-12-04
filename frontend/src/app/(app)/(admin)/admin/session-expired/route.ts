import { NextResponse, type NextRequest } from "next/server"

import { isOpenAccess } from "@/lib/access"
import { ADMIN_COOKIE } from "@/lib/session"

/** Clears a rejected admin credential, then sends the user to the right sign-in screen. */
export async function GET(request: NextRequest) {
  if (request.headers.get("sec-fetch-site") === "cross-site") {
    return new NextResponse(null, { status: 403 })
  }
  const location = (await isOpenAccess()) ? "/login?expired=1" : "/admin/login?expired=1"
  const response = new NextResponse(null, { status: 307, headers: { Location: location } })
  response.cookies.delete(ADMIN_COOKIE)
  return response
}
