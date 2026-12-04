const DEFAULT_CURRENCY = "BDT"
const TIME_ZONE = "Asia/Dhaka"

export function formatMoney(
  amount: string | number,
  currency: string = DEFAULT_CURRENCY,
): string {
  if (!Number.isFinite(Number(amount))) return String(amount)
  try {
    // Intl accepts decimal strings, which avoids float rounding of large amounts.
    return new Intl.NumberFormat("en-BD", {
      style: "currency",
      currency,
      maximumFractionDigits: 2,
    }).format(amount as `${number}`)
  } catch {
    return `${currency} ${Number(amount).toFixed(2)}`
  }
}

export function formatDateTime(iso: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  return new Intl.DateTimeFormat("en-GB", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: TIME_ZONE,
  }).format(date)
}

/** Formats a plain `YYYY-MM-DD` date (already a Dhaka calendar day) for axes. */
export function formatDay(isoDate: string): string {
  return new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "short",
    timeZone: "UTC",
  }).format(new Date(`${isoDate}T00:00:00Z`))
}

export function formatPercent(ratio: number): string {
  return new Intl.NumberFormat("en-US", {
    style: "percent",
    maximumFractionDigits: 1,
  }).format(ratio)
}

export { DEFAULT_CURRENCY }
