import { notFound } from "next/navigation"

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i

export function isUuid(value: string | undefined): value is string {
  return value !== undefined && UUID_PATTERN.test(value)
}

/** Path-param guard: a malformed id can never match a record. */
export function requireUuid(value: string): string {
  if (!isUuid(value)) notFound()
  return value
}
