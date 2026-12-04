"use client"

import type { ComponentProps } from "react"
import { Loader2 } from "lucide-react"

import { Button } from "@/components/ui/button"

type SubmitButtonProps = Omit<ComponentProps<typeof Button>, "type" | "disabled"> & {
  pending: boolean
  pendingLabel: string
}

export function SubmitButton({ pending, pendingLabel, children, ...props }: SubmitButtonProps) {
  return (
    <Button type="submit" disabled={pending} {...props}>
      {pending ? <Loader2 className="animate-spin" aria-hidden /> : null}
      {pending ? pendingLabel : children}
    </Button>
  )
}
