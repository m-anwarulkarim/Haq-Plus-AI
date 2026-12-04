import type { JsonObject } from "@/features/integrations/types"

/** A key/value row in an add/remove editor. `id` keeps React keys stable while rows change. */
export type Row = { id: string; key: string; value: string }

export type Converted<T> = { ok: true; value: T } | { ok: false; error: string }

export type FieldMeta = {
  key: string
  label: string
  hint: string
  placeholder?: string
}

let rowCounter = 0

export function newRow(key = "", value = ""): Row {
  rowCounter += 1
  return { id: `row-${Date.now()}-${rowCounter}`, key, value }
}

export function asString(value: unknown): string {
  if (typeof value === "string") return value
  if (typeof value === "number" && Number.isFinite(value)) return String(value)
  return ""
}

export function asObject(value: unknown): JsonObject | null {
  return value !== null && typeof value === "object" && !Array.isArray(value)
    ? (value as JsonObject)
    : null
}

/** Rows from a saved `{ label: value }` object. Ids are positional so server and client render alike. */
export function rowsFromObject(value: unknown, prefix: string): Row[] {
  const object = asObject(value)
  if (!object) return []
  return Object.entries(object).map(([key, entry], index) => ({
    id: `${prefix}-${index}`,
    key,
    value: asString(entry),
  }))
}

/** Rows with both cells filled become entries; half-filled rows are reported to the caller. */
export function rowsToObject(rows: readonly Row[], what: string): Converted<Record<string, string>> {
  const entries: Array<[string, string]> = []
  for (const row of rows) {
    const key = row.key.trim()
    const value = row.value.trim()
    if (!key && !value) continue
    if (!key || !value) return { ok: false, error: `${what}: fill in both cells of every row, or remove the row.` }
    entries.push([key, value])
  }
  return { ok: true, value: Object.fromEntries(entries) }
}

/** Copies the non-empty trimmed values of `fields` for `keys` into an object. */
export function pickText(fields: Readonly<Record<string, string>>, keys: readonly string[]): JsonObject {
  const picked: JsonObject = {}
  for (const key of keys) {
    const text = (fields[key] ?? "").trim()
    if (text) picked[key] = text
  }
  return picked
}

export function readFields<K extends string>(
  source: JsonObject | null,
  keys: readonly K[],
): Record<K, string> {
  const result = {} as Record<K, string>
  for (const key of keys) result[key] = asString(source?.[key])
  return result
}

export function parsePositiveNumber(text: string, label: string): Converted<number | null> {
  const trimmed = text.trim()
  if (!trimmed) return { ok: true, value: null }
  const parsed = Number(trimmed)
  if (!Number.isFinite(parsed) || parsed <= 0) return { ok: false, error: `${label} must be a number greater than 0.` }
  return { ok: true, value: parsed }
}

export function parseInteger(text: string, label: string, min: number, max: number): Converted<number | null> {
  const trimmed = text.trim()
  if (!trimmed) return { ok: true, value: null }
  const parsed = Number(trimmed)
  if (!Number.isInteger(parsed) || parsed < min || parsed > max) {
    return { ok: false, error: `${label} must be a whole number between ${min} and ${max}.` }
  }
  return { ok: true, value: parsed }
}
