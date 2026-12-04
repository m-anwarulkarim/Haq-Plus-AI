"use client"

import { useRef, useState, type FormEvent } from "react"
import { Loader2, Upload } from "lucide-react"

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { NativeSelect } from "@/features/admin/shared/components/native-select"
import { importProductsAction } from "@/features/integrations/actions/integration-actions"
import { ConfirmDialog } from "@/features/integrations/components/confirm-dialog"
import { FormField } from "@/features/integrations/components/form-field"
import { useOutcome } from "@/features/integrations/components/use-outcome"
import { IMPORT_MAX_BYTES, type IntegrationScope, type SyncResult } from "@/features/integrations/types"

export function ImportForm({ scope }: { scope: IntegrationScope }) {
  const formRef = useRef<HTMLFormElement>(null)
  const [replace, setReplace] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const [result, setResult] = useState<SyncResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const { pending, run } = useOutcome()

  function submit() {
    const form = formRef.current
    if (!form) return
    const data = new FormData(form)
    const file = data.get("file")
    if (!(file instanceof File) || file.size === 0) {
      setError("Choose a CSV, JSON or XML file first.")
      return
    }
    if (file.size > IMPORT_MAX_BYTES) {
      setError("The file is larger than 10 MB.")
      return
    }
    setError(null)
    run(
      () => importProductsAction(scope, data),
      (outcome) => {
        setConfirming(false)
        if (outcome.ok) {
          setResult(outcome.data)
          form.reset()
          setReplace(false)
        } else setError(outcome.message)
      },
    )
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault()
    if (replace) setConfirming(true)
    else submit()
  }

  return (
    <form ref={formRef} onSubmit={onSubmit} className="flex max-w-2xl flex-col gap-5" noValidate>
      <FormField id="import-file" label="Product file" hint="CSV, JSON or XML, up to 10 MB. The saved mapping (or the defaults) reads it.">
        <Input id="import-file" name="file" type="file" accept=".csv,.json,.xml,text/csv,application/json,text/xml,application/xml" aria-describedby="import-file-hint" />
      </FormField>
      <FormField id="import-format" label="Format" hint="Leave on automatic to detect it from the file.">
        <NativeSelect id="import-format" name="format" defaultValue="" className="max-w-xs" aria-describedby="import-format-hint">
          <option value="">Detect automatically</option>
          <option value="csv">CSV</option>
          <option value="json">JSON</option>
          <option value="xml">XML</option>
        </NativeSelect>
      </FormField>
      <div className="flex items-start gap-2">
        <Checkbox id="import-default-mapping" name="default_mapping" className="mt-0.5" />
        <div className="flex flex-col gap-0.5">
          <Label htmlFor="import-default-mapping">Ignore the saved mapping</Label>
          <p className="text-xs text-muted-foreground">
            Read the file with the default column names (id, name, price, description, image_url) instead. Use this when the file is flat but your store feed is nested.
          </p>
        </div>
      </div>
      <div className="flex items-start gap-2">
        <Checkbox id="import-replace" name="replace" checked={replace} onCheckedChange={(checked) => setReplace(checked === true)} className="mt-0.5" />
        <div className="flex flex-col gap-0.5">
          <Label htmlFor="import-replace">Replace the catalog</Label>
          <p className="text-xs text-muted-foreground">
            Products that are not in this file are deactivated. Without this option an import only adds and updates, and never deactivates anything.
          </p>
        </div>
      </div>
      {error ? (
        <Alert variant="destructive">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}
      <Button type="submit" className="self-start" disabled={pending}>
        {pending ? <Loader2 className="animate-spin" aria-hidden /> : <Upload aria-hidden />}
        {pending ? "Importing..." : "Import file"}
      </Button>
      <div aria-live="polite">
        {result ? (
          <Alert>
            <AlertTitle>Import finished</AlertTitle>
            <AlertDescription>
              {result.created} created, {result.updated} updated, {result.skipped} skipped, {result.deactivated} deactivated
              {result.categories !== undefined ? `, ${result.categories} categories` : ""}
              {result.variants !== undefined ? `, ${result.variants} variants` : ""}.
            </AlertDescription>
          </Alert>
        ) : null}
      </div>
      <ConfirmDialog
        open={confirming}
        onOpenChange={setConfirming}
        title="Replace the whole catalog?"
        description="Every product that is not in this file will be deactivated and hidden from the assistant. Reactivate them by importing or syncing them again."
        confirmLabel="Import and replace"
        pending={pending}
        onConfirm={submit}
      />
    </form>
  )
}
