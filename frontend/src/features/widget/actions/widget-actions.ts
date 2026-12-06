"use server"

import { revalidatePath } from "next/cache"

import { ApiRequestError } from "@/lib/http"
import { putWidgetSettings } from "@/features/widget/api/widget-api"
import type { SaveWidgetOutcome, WidgetScope, WidgetSettingsIn } from "@/features/widget/types"

function describe(error: ApiRequestError): string {
  if (error.status === 429) return "Too many requests. Wait a minute, then try again."
  if (error.status === 0) return "Could not reach the HaqPlus backend. Try again shortly."
  return error.message
}

async function save(scope: WidgetScope, body: WidgetSettingsIn, message: string): Promise<SaveWidgetOutcome> {
  try {
    const data = await putWidgetSettings(scope, body)
    if (scope.kind === "admin") revalidatePath("/admin", "layout")
    else revalidatePath("/settings/widget", "layout")
    return { ok: true, message, data }
  } catch (error) {
    if (error instanceof ApiRequestError) {
      return { ok: false, message: describe(error), status: error.status, fieldErrors: { ...error.fieldErrors } }
    }
    throw error
  }
}

export async function saveWidgetAction(scope: WidgetScope, body: WidgetSettingsIn): Promise<SaveWidgetOutcome> {
  return save(scope, body, "Appearance saved. The widget updates within a minute.")
}

/** PUT is a full replace, so sending only defaults resets everything. */
export async function resetWidgetAction(scope: WidgetScope): Promise<SaveWidgetOutcome> {
  const empty: WidgetSettingsIn = {
    primary_color: null,
    accent_color: null,
    title: null,
    greeting_en: null,
    greeting_bn: null,
    launcher_label: null,
    position: "right",
    logo_url: null,
    default_language: "auto",
    theme: "solid",
    require_name: true,
    require_phone: true,
    require_email: false,
    lead_fields_locked: false,
  }
  return save(scope, empty, "Appearance reset to defaults.")
}
