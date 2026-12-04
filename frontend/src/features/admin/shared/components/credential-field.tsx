import { CopyButton } from "@/features/admin/shared/components/copy-button"

type CredentialFieldProps = {
  label: string
  value: string
}

export function CredentialField({ label, value }: CredentialFieldProps) {
  return (
    <div className="flex flex-col gap-1.5">
      <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{label}</p>
      <div className="flex items-center gap-1 rounded-md border bg-muted/40 pl-3">
        <code className="min-w-0 flex-1 break-all py-2 font-mono text-xs">{value}</code>
        <CopyButton value={value} label={label.toLowerCase()} />
      </div>
    </div>
  )
}
