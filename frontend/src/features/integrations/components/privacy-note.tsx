import { ShieldCheck } from "lucide-react"

/** What customer data HaqPlus keeps from the orders feed and chat orders. */
export function PrivacyNote() {
  return (
    <aside className="flex gap-3 rounded-lg border bg-muted/40 p-4 text-sm" aria-label="Customer data and privacy">
      <ShieldCheck className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden />
      <div className="flex flex-col gap-1">
        <p className="font-medium">Customer data and privacy</p>
        <p className="text-muted-foreground">
          Orders store the customer&apos;s name, phone, email and shipping address, encrypted at rest. Lookups use keyed
          hashes, and contact details are never written to logs. The assistant only reveals an imported order to someone
          who proves the phone or email used on it. Platform administrators see masked values; each reveal is audit-logged.
          Contact details can be erased automatically after a retention period or on a customer&apos;s request, while the
          sale itself stays.
        </p>
      </div>
    </aside>
  )
}
