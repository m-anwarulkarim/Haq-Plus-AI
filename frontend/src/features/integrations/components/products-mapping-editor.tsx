"use client"

import { Checkbox } from "@/components/ui/checkbox"
import { Label } from "@/components/ui/label"
import { FieldGrid } from "@/features/integrations/components/field-grid"
import { MappingSection } from "@/features/integrations/components/mapping-section"
import { RowsEditor } from "@/features/integrations/components/rows-editor"
import { VariantsMappingEditor } from "@/features/integrations/components/variants-mapping-editor"
import {
  CATEGORY_FEED_FIELDS,
  PRODUCT_GROUPS,
  type ProductsMappingDraft,
} from "@/features/integrations/draft/products-mapping"

type ProductsMappingEditorProps = {
  draft: ProductsMappingDraft
  onChange: (draft: ProductsMappingDraft) => void
}

export function ProductsMappingEditor({ draft, onChange }: ProductsMappingEditorProps) {
  return (
    <div className="flex flex-col gap-3">
      <p className="text-sm text-muted-foreground">
        Tell HaqPlus where each value lives in your response. A path is dot-separated (<code>data.product.name</code>),
        can index a list (<code>images.0.url</code>) or collect from every element (<code>categories[].name</code>).
        Empty fields use the defaults shown in their help text and are never sent.
      </p>
      {PRODUCT_GROUPS.map((group, index) => (
        <MappingSection key={group.title} title={group.title} description={group.description} defaultOpen={index === 0}>
          <FieldGrid
            idPrefix={`map-${index}`}
            fields={group.fields}
            values={draft.fields}
            onChange={(key, value) => onChange({ ...draft, fields: { ...draft.fields, [key]: value } })}
          />
        </MappingSection>
      ))}
      <MappingSection
        title="Attributes"
        description="Free facts such as fabric or origin, shown to the assistant as label: value (max 30)."
      >
        <RowsEditor
          idPrefix="attribute"
          rows={draft.attributes}
          onChange={(attributes) => onChange({ ...draft, attributes })}
          keyLabel="Attribute label"
          valueLabel="Attribute path"
          keyPlaceholder="Fabric"
          valuePlaceholder="specs.fabric"
          addLabel="Add attribute"
          emptyText="No attributes mapped."
          max={30}
        />
      </MappingSection>
      <MappingSection
        title="Variants"
        description="Sizes, colours and other purchasable options of one product."
        defaultOpen={draft.variants.enabled}
      >
        <VariantsMappingEditor draft={draft.variants} onChange={(variants) => onChange({ ...draft, variants })} />
      </MappingSection>
      <MappingSection
        title="Categories feed mapping"
        description="Only needed when the categories live in a separate endpoint (set the Categories feed URL above)."
        defaultOpen={draft.categoryFeed.enabled}
      >
        <div className="flex items-center gap-2">
          <Checkbox
            id="category-feed-enabled"
            checked={draft.categoryFeed.enabled}
            onCheckedChange={(checked) =>
              onChange({ ...draft, categoryFeed: { ...draft.categoryFeed, enabled: checked === true } })
            }
          />
          <Label htmlFor="category-feed-enabled">Read category names and the tree from the categories feed</Label>
        </div>
        {draft.categoryFeed.enabled ? (
          <FieldGrid
            idPrefix="category-feed"
            fields={CATEGORY_FEED_FIELDS}
            values={draft.categoryFeed.fields}
            onChange={(key, value) =>
              onChange({
                ...draft,
                categoryFeed: { ...draft.categoryFeed, fields: { ...draft.categoryFeed.fields, [key]: value } },
              })
            }
          />
        ) : null}
      </MappingSection>
    </div>
  )
}
