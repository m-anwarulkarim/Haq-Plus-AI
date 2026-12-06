import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { KeyValueList } from "@/features/admin/shared/components/key-value-list"
import { ToneBadge } from "@/features/admin/shared/components/status-badges"
import { LlmSettingsCard } from "@/features/admin/system/components/llm-settings-card"
import type { SystemInfo } from "@/features/admin/system/types"

const BYTES_PER_MB = 1_000_000

export function SystemPanels({ system }: { system: SystemInfo }) {
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card>
        <CardHeader>
          <CardTitle>Runtime</CardTitle>
          <CardDescription>Read-only values from the backend configuration.</CardDescription>
        </CardHeader>
        <CardContent>
          <KeyValueList
            items={[
              { label: "Environment", value: system.environment },
              { label: "Version", value: system.version },
              { label: "Database", value: <ToneBadge tone={system.db_ok ? "green" : "red"}>{system.db_ok ? "Reachable" : "Unreachable"}</ToneBadge> },
              { label: "Business timezone", value: system.business_timezone },
              {
                label: "Access mode",
                value: (
                  <ToneBadge tone={system.open_access ? "amber" : "green"}>
                    {system.open_access ? "Open access (no passwords)" : "Secured"}
                  </ToneBadge>
                ),
              },
            ]}
          />
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>Assistant and limits</CardTitle>
        </CardHeader>
        <CardContent>
          <KeyValueList
            items={[
              { label: "Primary model", value: <code className="font-mono text-xs">{system.llm_model}</code> },
              {
                label: "Fallback models",
                value:
                  system.llm_fallback_models.length > 0 ? (
                    <div className="flex flex-col gap-1">
                      <ol className="flex list-decimal flex-col gap-0.5 pl-5">
                        {system.llm_fallback_models.map((model) => (
                          <li key={model}><code className="font-mono text-xs">{model}</code></li>
                        ))}
                      </ol>
                      <p className="text-xs text-muted-foreground">Tried in this order after the primary model, only when it hits its quota or is unavailable.</p>
                    </div>
                  ) : (
                    <span className="text-muted-foreground">None configured</span>
                  ),
              },
              { label: "LLM configured", value: <ToneBadge tone={system.llm_configured ? "green" : "red"}>{system.llm_configured ? "Yes" : "No API key"}</ToneBadge> },
              { label: "Storefront rate limit", value: `${system.storefront_rate_limit_per_minute} requests / minute` },
              { label: "Image upload limit", value: `${system.max_image_upload_bytes / BYTES_PER_MB} MB` },
              { label: "Private integration URLs", value: system.allow_private_integration_urls ? "Allowed" : "Blocked" },
            ]}
          />
        </CardContent>
      </Card>
      <LlmSettingsCard system={system} />
      <Card className="lg:col-span-2">
        <CardHeader>
          <CardTitle>How to secure this platform</CardTitle>
          <CardDescription>
            {system.open_access
              ? "Right now anyone who can reach the site can open the admin dashboard and every tenant."
              : "Passwords are enforced for the admin dashboard and every tenant."}
          </CardDescription>
        </CardHeader>
        <CardContent className="text-sm">
          <ol className="flex list-decimal flex-col gap-1.5 pl-5">
            <li>
              Set <code className="font-mono text-xs">OPEN_ACCESS=false</code> in the backend environment.
            </li>
            <li>
              Set <code className="font-mono text-xs">ADMIN_SECRET</code> to a long random value. Admins sign in with it at{" "}
              <code className="font-mono text-xs">/admin/login</code>.
            </li>
            <li>Restart the backend. Tenants then sign in with their own secret keys.</li>
          </ol>
        </CardContent>
      </Card>
    </div>
  )
}
