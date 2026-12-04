import { OrdersSection } from "@/features/integrations/sections/orders-section"

export default function IntegrationOrdersPage() {
  return <OrdersSection scope={{ kind: "tenant" }} basePath="/settings/integrations" />
}
