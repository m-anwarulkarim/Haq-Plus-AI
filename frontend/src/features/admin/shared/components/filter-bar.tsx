import Link from "next/link"
import type { ReactNode } from "react"
import { Search } from "lucide-react"

import { Button, buttonVariants } from "@/components/ui/button"
import { Label } from "@/components/ui/label"

type FilterBarProps = {
  /** Route the GET form submits to; submitting always resets pagination. */
  action: string
  label: string
  children: ReactNode
  /** Show the reset link only when some filter is active. */
  active: boolean
}

export function FilterBar({ action, label, children, active }: FilterBarProps) {
  return (
    <form
      action={action}
      method="get"
      role="search"
      aria-label={label}
      className="flex flex-wrap items-end gap-3 rounded-lg border bg-card p-3"
    >
      {children}
      <div className="flex items-center gap-2">
        <Button type="submit" size="default">
          <Search aria-hidden />
          Apply
        </Button>
        {active ? (
          <Link href={action} className={buttonVariants({ variant: "ghost" })}>
            Reset
          </Link>
        ) : null}
      </div>
    </form>
  )
}

export function FilterField({
  id,
  label,
  className,
  children,
}: {
  id: string
  label: string
  className?: string
  children: ReactNode
}) {
  return (
    <div className={`flex min-w-36 flex-col gap-1 ${className ?? ""}`}>
      <Label htmlFor={id} className="text-xs text-muted-foreground">
        {label}
      </Label>
      {children}
    </div>
  )
}
