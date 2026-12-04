import { RotateCw, Trash2 } from "lucide-react"

import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { deleteKeyAction, rotateKeyAction } from "@/features/admin/keys/actions/key-actions"
import { KeyActiveSwitch } from "@/features/admin/keys/components/key-active-switch"
import type { ApiKey } from "@/features/admin/keys/types"
import { ConfirmActionButton } from "@/features/admin/shared/components/confirm-action-button"
import { CopyButton } from "@/features/admin/shared/components/copy-button"
import { EmptyPanel } from "@/features/admin/shared/components/empty-panel"
import { CELL_CLASS, HEAD_CLASS, TableShell } from "@/features/admin/shared/components/table-shell"
import { formatDateTime } from "@/lib/format"

export function KeysTable({ keys }: { keys: readonly ApiKey[] }) {
  if (keys.length === 0) {
    return (
      <EmptyPanel
        title="No API keys"
        description="This tenant has no keys, so its widget and API are unreachable. Create one below."
      />
    )
  }

  return (
    <TableShell>
      <Table>
        <TableHeader>
          <TableRow className="bg-muted/40">
            <TableHead className={HEAD_CLASS}>Label</TableHead>
            <TableHead className={HEAD_CLASS}>Public key</TableHead>
            <TableHead className={HEAD_CLASS}>Active</TableHead>
            <TableHead className={HEAD_CLASS}>Created</TableHead>
            <TableHead className={HEAD_CLASS}>Last used</TableHead>
            <TableHead className={`${HEAD_CLASS} text-right`}>Actions</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {keys.map((key) => (
            <TableRow key={key.id}>
              <TableCell className={`${CELL_CLASS} font-medium`}>{key.label}</TableCell>
              <TableCell className={CELL_CLASS}>
                <span className="flex items-center gap-1">
                  <code className="font-mono text-xs">{key.public_key}</code>
                  <CopyButton value={key.public_key} label="public key" />
                </span>
              </TableCell>
              <TableCell className={CELL_CLASS}>
                <KeyActiveSwitch keyId={key.id} label={key.label} initial={key.is_active} />
              </TableCell>
              <TableCell className={`${CELL_CLASS} text-muted-foreground`}>{formatDateTime(key.created_at)}</TableCell>
              <TableCell className={`${CELL_CLASS} text-muted-foreground`}>
                {key.last_used_at ? formatDateTime(key.last_used_at) : "Never"}
              </TableCell>
              <TableCell className={CELL_CLASS}>
                <div className="flex items-center justify-end gap-1">
                  <ConfirmActionButton
                    variant="outline"
                    size="sm"
                    destructive={false}
                    title={`Rotate "${key.label}"?`}
                    description="A new secret is issued and the current one stops working immediately. Anything using the old secret must be updated."
                    confirmLabel="Rotate key"
                    action={rotateKeyAction.bind(null, key.id)}
                  >
                    <RotateCw aria-hidden />
                    Rotate
                  </ConfirmActionButton>
                  <ConfirmActionButton
                    variant="ghost"
                    size="icon-sm"
                    ariaLabel={`Delete key ${key.label}`}
                    title={`Delete "${key.label}"?`}
                    description="The key is revoked permanently. Anything still using it will be rejected."
                    confirmLabel="Delete key"
                    action={deleteKeyAction.bind(null, key.id)}
                  >
                    <Trash2 aria-hidden />
                  </ConfirmActionButton>
                </div>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableShell>
  )
}
