import "server-only"

export const API_BASE =
  process.env.API_INTERNAL_URL ??
  process.env.NEXT_PUBLIC_API_URL ??
  "http://localhost:8001"

export class ApiRequestError extends Error {
  constructor(
    public readonly status: number,
    message: string,
    /** Per-field validation messages from a 422 response, keyed by the last `loc` segment. */
    public readonly fieldErrors: Readonly<Record<string, string>> = {},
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

/** Collects `{loc, msg}` entries of a FastAPI 422 body into `{field: message}`. */
function extractFieldErrors(detail: unknown): Record<string, string> {
  const fields: Record<string, string> = {}
  if (!Array.isArray(detail)) return fields
  for (const entry of detail) {
    const { loc, msg } = (entry ?? {}) as { loc?: unknown; msg?: unknown }
    if (!Array.isArray(loc) || typeof msg !== "string") continue
    const field = loc[loc.length - 1]
    if (typeof field === "string" && !(field in fields)) fields[field] = msg
  }
  return fields
}

async function extractDetail(response: Response): Promise<{ message: string; fields: Record<string, string> }> {
  try {
    const data: unknown = await response.json()
    if (data && typeof data === "object" && "detail" in data) {
      const { detail } = data as { detail: unknown }
      if (typeof detail === "string") return { message: detail, fields: {} }
      if (Array.isArray(detail) && detail.length > 0) {
        const first = detail[0] as { msg?: unknown }
        if (typeof first?.msg === "string") return { message: first.msg, fields: extractFieldErrors(detail) }
      }
    }
  } catch {
    // Non-JSON error body: fall through to the generic message.
  }
  return { message: `Request failed (${response.status})`, fields: {} }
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
    const { message, fields } = await extractDetail(response)
    throw new ApiRequestError(response.status, message.slice(0, 300), fields)
  }
  const text = await response.text()
  return (text ? JSON.parse(text) : null) as T
}
