import { firstParam, type RawSearchParams } from "@/lib/search-params"
import { isUuid } from "@/lib/uuid"

type ParamValue = string | string[] | undefined

export function textParam(value: ParamValue, maxLength = 100): string | undefined {
  const text = firstParam(value)?.trim()
  return text ? text.slice(0, maxLength) : undefined
}

export function enumParam<T extends string>(value: ParamValue, allowed: readonly T[]): T | undefined {
  const raw = firstParam(value)
  return allowed.find((candidate) => candidate === raw)
}

export function uuidParam(value: ParamValue): string | undefined {
  const raw = firstParam(value)
  return isUuid(raw) ? raw : undefined
}

const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/

export function dateParam(value: ParamValue): string | undefined {
  const raw = firstParam(value)
  return raw && DATE_PATTERN.test(raw) ? raw : undefined
}

export type { RawSearchParams }
