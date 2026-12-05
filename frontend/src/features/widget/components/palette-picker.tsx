"use client"

import { PALETTE_PRESETS, type PalettePreset } from "@/features/widget/lib/presets"

type PalettePickerProps = {
  primary: string
  accent: string
  onPick: (preset: PalettePreset) => void
}

export function PalettePicker({ primary, accent, onPick }: PalettePickerProps) {
  return (
    <div role="group" aria-label="Colour presets" className="flex flex-wrap gap-2">
      {PALETTE_PRESETS.map((preset) => {
        const selected = preset.primary === primary.toLowerCase() && preset.accent === accent.toLowerCase()
        return (
          <button
            key={preset.name}
            type="button"
            aria-pressed={selected}
            onClick={() => onPick(preset)}
            className="flex min-h-9 items-center gap-2 rounded-lg border bg-card px-2.5 py-1.5 text-sm transition-colors hover:bg-muted focus-visible:outline-2 focus-visible:outline-ring aria-pressed:border-primary aria-pressed:ring-2 aria-pressed:ring-primary/30"
          >
            <span aria-hidden className="flex">
              <span className="size-4 rounded-full border border-black/10" style={{ background: preset.primary }} />
              <span className="-ml-1.5 size-4 rounded-full border border-black/10" style={{ background: preset.accent }} />
            </span>
            {preset.name}
          </button>
        )
      })}
    </div>
  )
}
