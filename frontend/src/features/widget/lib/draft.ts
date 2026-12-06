import { DEFAULT_ACCENT, DEFAULT_PRIMARY, isHex } from "@/features/widget/lib/color"
import { WIDGET_LIMITS, type WidgetDraft, type WidgetSettingsIn, type WidgetSettingsOut } from "@/features/widget/types"

export function draftFromSaved(saved: WidgetSettingsOut): WidgetDraft {
  return {
    primary_color: saved.primary_color ?? DEFAULT_PRIMARY,
    accent_color: saved.accent_color ?? DEFAULT_ACCENT,
    title: saved.title ?? "",
    greeting_en: saved.greeting_en ?? "",
    greeting_bn: saved.greeting_bn ?? "",
    launcher_label: saved.launcher_label ?? "",
    position: saved.position,
    logo_url: saved.logo_url ?? "",
    default_language: saved.default_language,
    theme: saved.theme,
    require_name: saved.require_name ?? true,
    require_phone: saved.require_phone ?? true,
    require_email: saved.require_email ?? false,
    lead_fields_locked: saved.lead_fields_locked ?? false,
  }
}

function orNull(value: string): string | null {
  const trimmed = value.trim()
  return trimmed === "" ? null : trimmed
}

/** Full-replace PUT body; colours equal to the built-in defaults are sent as-is (explicit brand choice). */
export function draftToPayload(draft: WidgetDraft): WidgetSettingsIn {
  return {
    primary_color: orNull(draft.primary_color),
    accent_color: orNull(draft.accent_color),
    title: orNull(draft.title),
    greeting_en: orNull(draft.greeting_en),
    greeting_bn: orNull(draft.greeting_bn),
    launcher_label: orNull(draft.launcher_label),
    position: draft.position,
    logo_url: orNull(draft.logo_url),
    default_language: draft.default_language,
    theme: draft.theme,
    require_name: draft.require_name,
    require_phone: draft.require_phone,
    require_email: draft.require_email,
    lead_fields_locked: draft.lead_fields_locked,
  }
}

/** Client-side mirror of the backend limits so most mistakes show up before saving. */
export function validateDraft(draft: WidgetDraft): Record<string, string> {
  const errors: Record<string, string> = {}
  if (!isHex(draft.primary_color)) errors.primary_color = "Use a 6-digit hex colour such as #1d4ed8."
  if (!isHex(draft.accent_color)) errors.accent_color = "Use a 6-digit hex colour such as #f59e0b."
  if (draft.title.length > WIDGET_LIMITS.title) errors.title = `At most ${WIDGET_LIMITS.title} characters.`
  if (draft.launcher_label.length > WIDGET_LIMITS.launcherLabel) {
    errors.launcher_label = `At most ${WIDGET_LIMITS.launcherLabel} characters.`
  }
  if (draft.greeting_en.length > WIDGET_LIMITS.greeting) errors.greeting_en = `At most ${WIDGET_LIMITS.greeting} characters.`
  if (draft.greeting_bn.length > WIDGET_LIMITS.greeting) errors.greeting_bn = `At most ${WIDGET_LIMITS.greeting} characters.`
  const logo = draft.logo_url.trim()
  if (logo && (!/^https:\/\//i.test(logo) || logo.length > WIDGET_LIMITS.logoUrl)) {
    errors.logo_url = "Use an https:// image address (at most 500 characters)."
  }
  return errors
}
