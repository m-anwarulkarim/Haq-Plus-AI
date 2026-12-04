import { SYNC_INTERVAL_OPTIONS } from "@/features/integrations/types"

/** "Every 6 hours", "Every 45 minutes" or "Manual only". */
export function describeInterval(minutes: number | null | undefined): string {
  if (minutes === null || minutes === undefined) return "Manual only"
  const preset = SYNC_INTERVAL_OPTIONS.find((option) => option.value === String(minutes))
  return preset ? preset.label : `Every ${minutes} minutes`
}

export function hostOf(url: string | null | undefined): string {
  if (!url) return "Not set"
  try {
    return new URL(url).host
  } catch {
    return url
  }
}
