import type { TranscriptMessage } from "@/features/admin/conversations/types"
import { formatDateTime } from "@/lib/format"
import { cn } from "@/lib/utils"

export function Transcript({ messages }: { messages: readonly TranscriptMessage[] }) {
  if (messages.length === 0) {
    return <p className="text-sm text-muted-foreground">This conversation has no messages.</p>
  }

  return (
    <ol className="flex flex-col gap-3" aria-label="Chat transcript">
      {messages.map((message, index) => {
        const fromCustomer = message.role === "user"
        return (
          <li key={`${message.at ?? "x"}-${index}`} className={cn("flex", fromCustomer ? "justify-start" : "justify-end")}>
            <div
              className={cn(
                "max-w-[85%] rounded-2xl px-3.5 py-2 text-sm",
                fromCustomer ? "rounded-bl-sm bg-muted" : "rounded-br-sm bg-primary text-primary-foreground",
              )}
            >
              <p className="mb-0.5 text-[11px] font-medium uppercase tracking-wide opacity-70">
                {fromCustomer ? "Customer" : "Assistant"}
                {message.at ? ` · ${formatDateTime(message.at)}` : ""}
              </p>
              <p className="whitespace-pre-wrap break-words">{message.content}</p>
            </div>
          </li>
        )
      })}
    </ol>
  )
}
