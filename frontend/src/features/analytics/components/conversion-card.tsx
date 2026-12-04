import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { formatPercent } from "@/lib/format"

type ConversionCardProps = {
  conversations: number
  orders: number
  rate: number
}

export function ConversionCard({ conversations, orders, rate }: ConversionCardProps) {
  const width = `${Math.min(100, Math.max(0, rate * 100))}%`

  return (
    <Card>
      <CardHeader>
        <CardTitle>Conversion today</CardTitle>
        <CardDescription>Conversations that ended in an order.</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <p className="text-3xl font-semibold tabular-nums">{formatPercent(rate)}</p>
        <div
          role="progressbar"
          aria-label="Conversion rate"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={Math.round(rate * 100)}
          className="h-2 overflow-hidden rounded-full bg-muted"
        >
          <div className="h-full rounded-full bg-primary" style={{ width }} />
        </div>
        <p className="text-sm text-muted-foreground">
          {orders} {orders === 1 ? "order" : "orders"} from {conversations}{" "}
          {conversations === 1 ? "conversation" : "conversations"}
        </p>
      </CardContent>
    </Card>
  )
}
