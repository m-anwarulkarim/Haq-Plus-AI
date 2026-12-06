import type { IntegrationScope } from "@/features/integrations/types"

/** Which API the widget screens talk to: the signed-in tenant, or a tenant managed by an admin. */
export type WidgetScope = IntegrationScope

export const WIDGET_POSITIONS = ["right", "left"] as const
export type WidgetPosition = (typeof WIDGET_POSITIONS)[number]

export const WIDGET_LANGUAGES = ["auto", "en", "bn"] as const
export type WidgetLanguage = (typeof WIDGET_LANGUAGES)[number]

export const WIDGET_THEMES = ["solid", "gradient"] as const
export type WidgetTheme = (typeof WIDGET_THEMES)[number]

/** Editable widget appearance (what the form holds and PUT sends; empty strings mean "default"). */
export type WidgetDraft = {
  primary_color: string
  accent_color: string
  title: string
  greeting_en: string
  greeting_bn: string
  launcher_label: string
  position: WidgetPosition
  logo_url: string
  default_language: WidgetLanguage
  theme: WidgetTheme
  require_name: boolean
  require_phone: boolean
  require_email: boolean
  lead_fields_locked: boolean
}

/** `PUT` body: null resets a field to its default. */
export type WidgetSettingsIn = {
  primary_color: string | null
  accent_color: string | null
  title: string | null
  greeting_en: string | null
  greeting_bn: string | null
  launcher_label: string | null
  position: WidgetPosition
  logo_url: string | null
  default_language: WidgetLanguage
  theme: WidgetTheme
  require_name: boolean
  require_phone: boolean
  require_email: boolean
  lead_fields_locked?: boolean
}

export type WidgetDefaults = {
  title: string
  greeting_en: string
  greeting_bn: string
}

/** `GET/PUT` response. */
export type WidgetSettingsOut = {
  primary_color: string | null
  accent_color: string | null
  title: string | null
  greeting_en: string | null
  greeting_bn: string | null
  launcher_label: string | null
  position: WidgetPosition
  logo_url: string | null
  default_language: WidgetLanguage
  theme: WidgetTheme
  require_name: boolean
  require_phone: boolean
  require_email: boolean
  lead_fields_locked: boolean
  updated_at: string | null
  warnings: string[]
  defaults: WidgetDefaults
}

export type SaveWidgetOutcome =
  | { ok: true; message: string; data: WidgetSettingsOut }
  | { ok: false; message: string; status: number; fieldErrors: Record<string, string> }

export const WIDGET_LIMITS = {
  title: 60,
  greeting: 300,
  launcherLabel: 40,
  logoUrl: 500,
} as const
