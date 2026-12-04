import "server-only"

export const API_BASE =
  process.env.API_INTERNAL_URL ??
  process.env.NEXT_PUBLIC_API_URL ??
  "http://localhost:8001"

export class ApiRequestError extends Error {
  constructor(
    public readonly status: number,
    message: string,
  ) {
    super(message)
    this.name = "ApiRequestError"
  }
}

export type HttpMethod = "GET" | "POST" | "PUT" | "PATCH" | "DELETE"

export type RawRequest = {
  path: string
  method: HttpMethod
  headers: Record<string, string>
  body?: unknown
}

async function extractDetail(response: Response): Promise<string> {
  try {
    const data: unknown = await response.json()
    if (data && typeof data === "object" && "detail" in data) {
      const { detail } = data as { detail: unknown }
      if (typeof detail === "string") return detail
      if (Array.isArray(detail) && detail.length > 0) {
        const first = detail[0] as { msg?: unknown }
        if (typeof first?.msg === "string") return first.msg
      }
    }
  } catch {
    // Non-JSON error body: fall through to the generic message.
  }
  return `Request failed (${response.status})`
}

/** Sends the request and returns the raw response; network failures become ApiRequestError(0). */
export async function sendRequest({ path, method, headers, body }: RawRequest): Promise<Response> {
  try {
    const isForm = body instanceof FormData
    return await fetch(`${API_BASE}/api/v1${path}`, {
      method,
      cache: "no-store",
      headers: {
        ...headers,
        // Multipart bodies get their boundary header from fetch itself.
        ...(body === undefined || isForm ? {} : { "Content-Type": "application/json" }),
      },
      body: body === undefined ? undefined : isForm ? body : JSON.stringify(body),
    })
  } catch {
    throw new ApiRequestError(0, "Could not reach the backend service.")
  }
}

/** Throws ApiRequestError for non-2xx; tolerates empty bodies (204 / DELETE). */
export async function readJson<T>(response: Response): Promise<T> {
  if (!response.ok) {
    throw new ApiRequestError(response.status, (await extractDetail(response)).slice(0, 300))
  }
  const text = await response.text()
  return (text ? JSON.parse(text) : null) as T
}
