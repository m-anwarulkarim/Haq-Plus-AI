"use client"

import { useState } from "react"
import { Loader2, PlugZap, Save } from "lucide-react"
import { toast } from "sonner"

import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { previewOrdersAction, saveOrdersFeedAction } from "@/features/integrations/actions/integration-actions"
import { FormField } from "@/features/integrations/components/form-field"
import { OrdersMappingEditor } from "@/features/integrations/components/orders-mapping-editor"
import { OrdersPreview } from "@/features/integrations/components/orders-preview"
import { PaginationEditor } from "@/features/integrations/components/pagination-editor"
import { ScheduleSelect } from "@/features/integrations/components/schedule-select"
import { useOutcome } from "@/features/integrations/components/use-outcome"
import {
  ordersFeedFromSaved,
  ordersFeedToPatch,
  ordersFeedToPreviewInput,
  type OrdersFeedDraft,
} from "@/features/integrations/draft/connection"
import type { Integration, IntegrationScope, OrdersPreviewResult } from "@/features/integrations/types"

type OrdersFeedFormProps = {
  scope: IntegrationScope
  integration: Integration
}

export function OrdersFeedForm({ scope, integration }: OrdersFeedFormProps) {
  const [draft, setDraft] = useState<OrdersFeedDraft>(() => ordersFeedFromSaved(integration))
  const [formError, setFormError] = useState<string | null>(null)
  const [preview, setPreview] = useState<OrdersPreviewResult | null>(null)
  const save = useOutcome()
  const test = useOutcome()

  function submit() {
    const patch = ordersFeedToPatch(draft)
    if (!patch.ok) {
      setFormError(patch.error)
      return
    }
    setFormError(null)
    save.run(() => saveOrdersFeedAction(scope, patch.value), (outcome) => {
      if (!outcome.ok) setFormError(outcome.message)
    })
  }

  function runPreview() {
    const input = ordersFeedToPreviewInput(draft, integration)
    if (!input.ok) {
      setFormError(input.error)
      toast.error(input.error)
      return
    }
    setFormError(null)
    test.run(() => previewOrdersAction(scope, input.value), (outcome) => {
      if (outcome.ok) setPreview(outcome.data)
      else setFormError(outcome.message)
    }, { quiet: true })
  }

  return (
    <div className="flex flex-col gap-5">
      <Card>
        <CardHeader>
          <CardTitle>Orders feed</CardTitle>
          <CardDescription>
            HaqPlus reads your orders (history and later status changes) so the assistant can answer
            &quot;where is my order?&quot; and the dashboard shows fulfilment. Authentication and response format
            are taken from the Connection page.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-5">
          <div className="grid gap-5 lg:grid-cols-2">
            <FormField id="orders_sync_url" label="Orders sync URL (GET)" hint="Leave empty to switch the orders feed off.">
              <Input
                id="orders_sync_url"
                value={draft.orders_sync_url}
                onChange={(event) => setDraft({ ...draft, orders_sync_url: event.target.value })}
                placeholder="https://shop.example.com/api/orders"
                autoComplete="off"
                spellCheck={false}
                aria-describedby="orders_sync_url-hint"
              />
            </FormField>
            <FormField
              id="orders_updated_since_param"
              label="Updated-since parameter"
              hint="Optional query name (e.g. updated_since). After a complete sync HaqPlus adds the previous start time so you can return only changed orders."
            >
              <Input
                id="orders_updated_since_param"
                value={draft.orders_updated_since_param}
                onChange={(event) => setDraft({ ...draft, orders_updated_since_param: event.target.value })}
                placeholder="updated_since"
                autoComplete="off"
                spellCheck={false}
                aria-describedby="orders_updated_since_param-hint"
              />
            </FormField>
          </div>
          <div className="max-w-sm">
            <ScheduleSelect
              id="orders_sync_interval"
              label="Automatic orders sync"
              hint="Needs an orders sync URL."
              value={draft.orders_sync_interval}
              onChange={(value) => setDraft({ ...draft, orders_sync_interval: value })}
              disabled={!draft.orders_sync_url.trim()}
            />
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Pagination</CardTitle>
          <CardDescription>Same model as the product feed.</CardDescription>
        </CardHeader>
        <CardContent>
          <PaginationEditor
            idPrefix="orders-pagination"
            draft={draft.pagination}
            onChange={(pagination) => setDraft({ ...draft, pagination })}
          />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Orders mapping</CardTitle>
          <CardDescription>Where each order value lives, plus your status words.</CardDescription>
        </CardHeader>
        <CardContent>
          <OrdersMappingEditor draft={draft.mapping} onChange={(mapping) => setDraft({ ...draft, mapping })} />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Preview</CardTitle>
          <CardDescription>Reads the first page with the values above. Nothing is written; contact details are masked.</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <Button type="button" variant="outline" className="self-start" onClick={runPreview} disabled={test.pending}>
            {test.pending ? <Loader2 className="animate-spin" aria-hidden /> : <PlugZap aria-hidden />}
            {test.pending ? "Reading feed..." : "Test orders feed"}
          </Button>
          <div aria-live="polite">{preview ? <OrdersPreview result={preview} /> : null}</div>
        </CardContent>
      </Card>

      <div className="sticky bottom-0 z-10 flex flex-wrap items-center gap-3 rounded-lg border bg-background/95 p-3 backdrop-blur">
        <Button type="button" onClick={submit} disabled={save.pending}>
          {save.pending ? <Loader2 className="animate-spin" aria-hidden /> : <Save aria-hidden />}
          {save.pending ? "Saving..." : "Save orders feed"}
        </Button>
        {formError ? (
          <Alert variant="destructive" className="flex-1">
            <AlertDescription>{formError}</AlertDescription>
          </Alert>
        ) : (
          <p className="text-xs text-muted-foreground">Saving keeps the product connection unchanged.</p>
        )}
      </div>
    </div>
  )
}
