import type { ReactNode } from "react"

type ErrorStateProps = {
  title?: string
  description: string
  children?: ReactNode
}

export function ErrorState({ title = "Something went wrong", description, children }: ErrorStateProps) {
  return (
    <div
      role="alert"
      className="flex flex-col items-center justify-center gap-3 rounded-lg border border-destructive/40 p-12 text-center"
    >
      <p className="font-medium">{title}</p>
      <p className="text-sm text-muted-foreground">{description}</p>
      {children}
    </div>
  )
}
