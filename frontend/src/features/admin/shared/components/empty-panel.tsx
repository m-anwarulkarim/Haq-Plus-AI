import Link from "next/link"

import { buttonVariants } from "@/components/ui/button"

type EmptyPanelProps = {
  title: string
  description: string
  action?: { label: string; href: string }
}

export function EmptyPanel({ title, description, action }: EmptyPanelProps) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 rounded-lg border border-dashed bg-card p-12 text-center">
      <p className="font-medium">{title}</p>
      <p className="max-w-md text-sm text-muted-foreground">{description}</p>
      {action ? (
        <Link href={action.href} className={buttonVariants({ variant: "outline", size: "sm" })}>
          {action.label}
        </Link>
      ) : null}
    </div>
  )
}
