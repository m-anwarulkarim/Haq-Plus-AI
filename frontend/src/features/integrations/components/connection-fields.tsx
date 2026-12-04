"use client"

import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { NativeSelect } from "@/features/admin/shared/components/native-select"
import { describedBy, FormField } from "@/features/integrations/components/form-field"
import { ScheduleSelect } from "@/features/integrations/components/schedule-select"
import type { ConnectionDraft } from "@/features/integrations/draft/connection"
import { RESPONSE_FORMATS, type ResponseFormat } from "@/features/integrations/types"

type ConnectionFieldsProps = {
  draft: ConnectionDraft
  hasSavedToken: boolean
  onChange: (draft: ConnectionDraft) => void
}

type TextFieldProps = {
  id: string
  label: string
  hint: string
  value: string
  placeholder?: string
  type?: string
  onChange: (value: string) => void
}

function TextField({ id, label, hint, value, placeholder, type = "text", onChange }: TextFieldProps) {
  return (
    <FormField id={id} label={label} hint={hint}>
      <Input
        id={id}
        type={type}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder={placeholder}
        autoComplete="off"
        spellCheck={false}
        aria-describedby={describedBy(id, true, false)}
      />
    </FormField>
  )
}

export function ConnectionFields({ draft, hasSavedToken, onChange }: ConnectionFieldsProps) {
  const set = <K extends keyof ConnectionDraft>(key: K, value: ConnectionDraft[K]) =>
    onChange({ ...draft, [key]: value })

  return (
    <div className="flex flex-col gap-5">
      <div className="grid gap-5 lg:grid-cols-2">
        <TextField
          id="products_url"
          label="Products feed URL (GET)"
          hint="Public http(s) URL that returns your catalog. Redirects are not followed; max 5 MB per page."
          placeholder="https://shop.example.com/api/products"
          value={draft.products_url}
          onChange={(value) => set("products_url", value)}
        />
        <TextField
          id="orders_url"
          label="Orders push URL (POST)"
          hint="HaqPlus sends each confirmed order here as JSON with an Idempotency-Key header."
          placeholder="https://shop.example.com/api/orders"
          value={draft.orders_url}
          onChange={(value) => set("orders_url", value)}
        />
        <TextField
          id="categories_url"
          label="Categories feed URL (optional)"
          hint="Use this only if categories live in a separate endpoint; map it under Categories feed mapping."
          placeholder="https://shop.example.com/api/categories"
          value={draft.categories_url}
          onChange={(value) => set("categories_url", value)}
        />
        <TextField
          id="validate_url"
          label="Live order check URL (optional)"
          hint="Before an order is created, HaqPlus POSTs its items here to confirm current price and stock. Your store replies {ok: true|false}. Leave empty to skip the check."
          placeholder="https://shop.example.com/api/orders/validate"
          value={draft.validate_url}
          onChange={(value) => set("validate_url", value)}
        />
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <TextField
          id="auth_header_name"
          label="Auth header name"
          hint="Usually Authorization or X-Api-Key. Sent on every request to your store."
          value={draft.auth_header_name}
          onChange={(value) => set("auth_header_name", value)}
        />
        <FormField
          id="auth_token"
          label="Auth token"
          hint={
            hasSavedToken
              ? "Token saved. Leave blank to keep it, or type a new one to replace it. It is never shown again."
              : "Sent verbatim as the header value, e.g. Bearer abc123. Stored encrypted and never shown again."
          }
        >
          <Input
            id="auth_token"
            type="password"
            value={draft.auth_token}
            onChange={(event) => set("auth_token", event.target.value)}
            autoComplete="new-password"
            placeholder={hasSavedToken ? "Token saved" : "Bearer ..."}
            aria-describedby="auth_token-hint"
          />
        </FormField>
        <FormField id="response_format" label="Response format" hint="How your feed is encoded. CSV cannot carry variants.">
          <NativeSelect
            id="response_format"
            value={draft.response_format}
            onChange={(event) => set("response_format", event.target.value as ResponseFormat)}
            aria-describedby="response_format-hint"
          >
            {RESPONSE_FORMATS.map((format) => (
              <option key={format} value={format}>
                {format.toUpperCase()}
              </option>
            ))}
          </NativeSelect>
        </FormField>
      </div>

      {hasSavedToken ? (
        <div className="flex items-center gap-2">
          <Checkbox
            id="clear_token"
            checked={draft.clear_token}
            onCheckedChange={(checked) => set("clear_token", checked === true)}
          />
          <Label htmlFor="clear_token">Remove the saved token on save</Label>
        </div>
      ) : null}

      <div className="max-w-sm">
        <ScheduleSelect
          id="sync_interval"
          label="Automatic product sync"
          hint="Saving a new schedule makes the first run due immediately. Manual syncs always work."
          value={draft.sync_interval}
          onChange={(value) => set("sync_interval", value)}
        />
      </div>
    </div>
  )
}
