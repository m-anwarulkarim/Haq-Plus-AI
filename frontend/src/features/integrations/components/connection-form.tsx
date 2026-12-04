"use client"

import { useState } from "react"
import { Loader2, Save } from "lucide-react"

import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { saveConnectionAction } from "@/features/integrations/actions/integration-actions"
import { ConnectionFields } from "@/features/integrations/components/connection-fields"
import { PaginationEditor } from "@/features/integrations/components/pagination-editor"
import { ProductsMappingEditor } from "@/features/integrations/components/products-mapping-editor"
import { TestPanel } from "@/features/integrations/components/test-panel"
import { useOutcome } from "@/features/integrations/components/use-outcome"
import {
  connectionFromSaved,
  connectionToPatch,
  connectionToTestInput,
  type ConnectionDraft,
} from "@/features/integrations/draft/connection"
import { paginationFromSaved } from "@/features/integrations/draft/pagination"
import { productsMappingFromSaved } from "@/features/integrations/draft/products-mapping"
import type { Integration, IntegrationScope, SuggestionResult } from "@/features/integrations/types"

type ConnectionFormProps = {
  scope: IntegrationScope
  integration: Integration | null
}

export function ConnectionForm({ scope, integration }: ConnectionFormProps) {
  const [draft, setDraft] = useState<ConnectionDraft>(() => connectionFromSaved(integration))
  const [hasToken, setHasToken] = useState(integration?.has_auth_token ?? false)
  const [formError, setFormError] = useState<string | null>(null)
  const { pending, run } = useOutcome()

  function save() {
    const patch = connectionToPatch(draft)
    if (!patch.ok) {
      setFormError(patch.error)
      return
    }
    setFormError(null)
    run(
      () => saveConnectionAction(scope, patch.value),
      (outcome) => {
        if (!outcome.ok) {
          setFormError(outcome.message)
          return
        }
        setHasToken(outcome.data.has_auth_token)
        setDraft((current) => ({ ...current, auth_token: "", clear_token: false }))
      },
    )
  }

  function apply(suggestion: SuggestionResult) {
    setDraft((current) => ({
      ...current,
      mapping: productsMappingFromSaved(suggestion.mapping),
      pagination: suggestion.pagination ? paginationFromSaved(suggestion.pagination) : current.pagination,
    }))
  }

  return (
    <div className="flex flex-col gap-5">
      <Card>
        <CardHeader>
          <CardTitle>Connection</CardTitle>
          <CardDescription>Where HaqPlus reads your catalog and sends orders. Everything is saved together.</CardDescription>
        </CardHeader>
        <CardContent>
          <ConnectionFields draft={draft} hasSavedToken={hasToken} onChange={setDraft} />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Pagination</CardTitle>
          <CardDescription>Only needed when your feed returns the catalog in several pages.</CardDescription>
        </CardHeader>
        <CardContent>
          <PaginationEditor
            idPrefix="products-pagination"
            draft={draft.pagination}
            onChange={(pagination) => setDraft({ ...draft, pagination })}
          />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Field mapping</CardTitle>
          <CardDescription>Maps your feed to HaqPlus product fields.</CardDescription>
        </CardHeader>
        <CardContent>
          <ProductsMappingEditor draft={draft.mapping} onChange={(mapping) => setDraft({ ...draft, mapping })} />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Test and suggest</CardTitle>
          <CardDescription>Check what HaqPlus would read before you save, or let the AI propose a mapping.</CardDescription>
        </CardHeader>
        <CardContent>
          <TestPanel
            scope={scope}
            buildInput={() => connectionToTestInput(draft, hasToken)}
            onApply={apply}
          />
        </CardContent>
      </Card>

      <div className="sticky bottom-0 z-10 flex flex-wrap items-center gap-3 rounded-lg border bg-background/95 p-3 backdrop-blur">
        <Button type="button" onClick={save} disabled={pending}>
          {pending ? <Loader2 className="animate-spin" aria-hidden /> : <Save aria-hidden />}
          {pending ? "Saving..." : "Save connection"}
        </Button>
        {formError ? (
          <Alert variant="destructive" className="flex-1">
            <AlertDescription>{formError}</AlertDescription>
          </Alert>
        ) : (
          <p className="text-xs text-muted-foreground">
            Saving keeps your orders feed and webhook settings untouched.
          </p>
        )}
      </div>
    </div>
  )
}
