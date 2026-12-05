import { ErrorState } from "@/components/shared/error-state"
import { getWidgetSettings } from "@/features/widget/api/widget-api"
import { AppearanceForm } from "@/features/widget/components/appearance-form"
import type { WidgetScope, WidgetSettingsOut } from "@/features/widget/types"
import { messageOrRethrow } from "@/lib/api-server"

/** Loads the saved appearance for a scope (tenant or admin) and renders the editor with its live preview. */
export async function AppearanceSection({ scope }: { scope: WidgetScope }) {
  let settings: WidgetSettingsOut
  try {
    settings = await getWidgetSettings(scope)
  } catch (error) {
    return <ErrorState description={messageOrRethrow(error)} />
  }
  return <AppearanceForm scope={scope} initial={settings} />
}
