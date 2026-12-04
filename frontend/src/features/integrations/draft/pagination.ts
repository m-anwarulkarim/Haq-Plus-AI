import type { JsonObject } from "@/features/integrations/types"
import {
  asObject,
  asString,
  parseInteger,
  pickText,
  readFields,
  type Converted,
  type FieldMeta,
} from "@/features/integrations/draft/shared"

export const PAGINATION_TYPES = ["none", "page", "offset", "cursor", "next_url"] as const
export type PaginationType = (typeof PAGINATION_TYPES)[number]

const TEXT_KEYS = [
  "page_param",
  "size_param",
  "offset_param",
  "limit_param",
  "cursor_param",
  "next_cursor_path",
  "next_url_path",
] as const
const NUMBER_KEYS = ["page_size", "start_page", "max_pages", "max_items"] as const
const ALL_KEYS = [...TEXT_KEYS, ...NUMBER_KEYS] as const
export type PaginationFieldKey = (typeof ALL_KEYS)[number]

export type PaginationDraft = {
  type: PaginationType
  fields: Record<PaginationFieldKey, string>
  link_header: boolean
}

export const PAGINATION_LABELS: Record<PaginationType, { label: string; hint: string }> = {
  none: { label: "No pagination", hint: "One response contains the whole catalog." },
  page: { label: "Page number", hint: "?page=1, ?page=2 ... until an empty page." },
  offset: { label: "Offset / limit", hint: "?offset=0&limit=100, advancing by the items received." },
  cursor: { label: "Cursor token", hint: "Each response carries a token for the next request." },
  next_url: { label: "Next URL / Link header", hint: "Each response points at the next page." },
}

export const PAGINATION_FIELDS: Record<PaginationType, readonly PaginationFieldKey[]> = {
  none: [],
  page: ["page_param", "size_param", "page_size", "start_page"],
  offset: ["offset_param", "limit_param", "page_size"],
  cursor: ["cursor_param", "next_cursor_path"],
  next_url: ["next_url_path"],
}

const CAPS: readonly PaginationFieldKey[] = ["max_pages", "max_items"]

export const PAGINATION_META: Record<PaginationFieldKey, FieldMeta> = {
  page_param: { key: "page_param", label: "Page parameter", hint: "Query name for the page number.", placeholder: "page" },
  size_param: { key: "size_param", label: "Page size parameter", hint: "Optional. Query name for how many items per page.", placeholder: "per_page" },
  page_size: { key: "page_size", label: "Page size", hint: "Items requested per page (1-1000).", placeholder: "100" },
  start_page: { key: "start_page", label: "First page number", hint: "0 or 1.", placeholder: "1" },
  offset_param: { key: "offset_param", label: "Offset parameter", hint: "Query name for the offset.", placeholder: "offset" },
  limit_param: { key: "limit_param", label: "Limit parameter", hint: "Query name for the page length.", placeholder: "limit" },
  cursor_param: { key: "cursor_param", label: "Cursor parameter", hint: "Query name that carries the token.", placeholder: "cursor" },
  next_cursor_path: { key: "next_cursor_path", label: "Next-cursor path", hint: "Where the next token sits in the response, e.g. meta.next.", placeholder: "meta.next_cursor" },
  next_url_path: { key: "next_url_path", label: "Next-URL path", hint: "Where the next page URL sits in the response, e.g. links.next. Must stay on the same host.", placeholder: "links.next" },
  max_pages: { key: "max_pages", label: "Max pages", hint: "Safety cap (default 200, hard limit 1000).", placeholder: "200" },
  max_items: { key: "max_items", label: "Max items", hint: "Safety cap (default and hard limit 100,000).", placeholder: "100000" },
}

export function capFields(type: PaginationType): readonly PaginationFieldKey[] {
  return type === "none" ? [] : CAPS
}

export function emptyPagination(): PaginationDraft {
  return { type: "none", fields: readFields(null, ALL_KEYS), link_header: false }
}

export function paginationFromSaved(saved: JsonObject | null): PaginationDraft {
  const source = asObject(saved)
  const raw = asString(source?.type)
  const type = PAGINATION_TYPES.find((candidate) => candidate === raw) ?? "none"
  return { type, fields: readFields(source, ALL_KEYS), link_header: source?.link_header === true }
}

export function paginationToPayload(draft: PaginationDraft, label: string): Converted<JsonObject | null> {
  if (draft.type === "none") return { ok: true, value: null }

  const relevant = [...PAGINATION_FIELDS[draft.type], ...CAPS]
  const payload: JsonObject = { type: draft.type, ...pickText(draft.fields, relevant.filter(isTextKey)) }

  const ranges: Record<(typeof NUMBER_KEYS)[number], [number, number]> = {
    page_size: [1, 1000],
    start_page: [0, 1],
    max_pages: [1, 1000],
    max_items: [1, 100000],
  }
  for (const key of relevant.filter(isNumberKey)) {
    const [min, max] = ranges[key]
    const parsed = parseInteger(draft.fields[key], `${label}: ${PAGINATION_META[key].label}`, min, max)
    if (!parsed.ok) return parsed
    if (parsed.value !== null) payload[key] = parsed.value
  }
  if (draft.type === "next_url") {
    if (draft.link_header) payload.link_header = true
    if (!draft.link_header && !draft.fields.next_url_path.trim()) {
      return { ok: false, error: `${label}: set a next-URL path or enable the Link header.` }
    }
  }
  if (draft.type === "cursor" && !draft.fields.next_cursor_path.trim()) {
    return { ok: false, error: `${label}: set the path of the next cursor.` }
  }
  return { ok: true, value: payload }
}

function isTextKey(key: PaginationFieldKey): key is (typeof TEXT_KEYS)[number] {
  return (TEXT_KEYS as readonly string[]).includes(key)
}

function isNumberKey(key: PaginationFieldKey): key is (typeof NUMBER_KEYS)[number] {
  return (NUMBER_KEYS as readonly string[]).includes(key)
}
