import { ProductsSection } from "@/features/integrations/sections/products-section"

export default function IntegrationProductsPage() {
  return <ProductsSection scope={{ kind: "tenant" }} />
}
