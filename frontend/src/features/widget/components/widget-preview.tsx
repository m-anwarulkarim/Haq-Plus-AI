"use client"

import { useState } from "react"
import { MessageCircle, Send, X } from "lucide-react"

import { ChoiceGroup } from "@/features/widget/components/choice-group"
import {
  DEFAULT_ACCENT,
  DEFAULT_PRIMARY,
  gradientCss,
  isHex,
  readableText,
  tint,
} from "@/features/widget/lib/color"
import { PREVIEW_COPY, type PreviewLang } from "@/features/widget/lib/preview-copy"
import type { WidgetDefaults, WidgetDraft } from "@/features/widget/types"
import { cn } from "@/lib/utils"

type WidgetPreviewProps = {
  draft: WidgetDraft
  defaults: WidgetDefaults
}

const LANGUAGE_OPTIONS = [
  { value: "en", label: "English" },
  { value: "bn", label: "বাংলা" },
] as const

function initialLanguage(draft: WidgetDraft): PreviewLang {
  return draft.default_language === "bn" ? "bn" : "en"
}

/**
 * A faithful miniature of `public/widget.js`: same colour logic (auto text colour by contrast,
 * gradient derived from the primary), same layout, mirrored for `position: left`.
 */
export function WidgetPreview({ draft, defaults }: WidgetPreviewProps) {
  const [lang, setLang] = useState<PreviewLang>(() => initialLanguage(draft))
  const copy = PREVIEW_COPY[lang]
  const primary = isHex(draft.primary_color) ? draft.primary_color : DEFAULT_PRIMARY
  const accent = isHex(draft.accent_color) ? draft.accent_color : DEFAULT_ACCENT
  const gradient = draft.theme === "gradient"
  const surface = gradient ? gradientCss(primary) : primary
  const onPrimary = readableText(primary)
  const onAccent = readableText(accent)
  const title = draft.title.trim() || (lang === "bn" ? copy.defaultTitle : defaults.title)
  const greeting =
    (lang === "bn" ? draft.greeting_bn : draft.greeting_en).trim() ||
    (lang === "bn" ? defaults.greeting_bn : defaults.greeting_en)
  const label = draft.launcher_label.trim()
  const mirrored = draft.position === "left"
  const logo = /^https:\/\//i.test(draft.logo_url.trim()) ? draft.logo_url.trim() : ""

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold">Live preview</h2>
        <ChoiceGroup label="Preview language" value={lang} options={LANGUAGE_OPTIONS} onChange={setLang} />
      </div>

      <div
        className="relative flex min-h-[34rem] flex-col justify-end gap-3 overflow-hidden rounded-xl border bg-gradient-to-br from-slate-100 to-slate-200 p-4 text-slate-900"
        lang={lang}
        role="img"
        aria-label="Preview of the chat widget with the current settings"
      >
        <div
          className={cn(
            "flex w-full max-w-[22rem] flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xl",
            mirrored ? "self-start" : "self-end",
          )}
        >
          <div className="flex items-center gap-2.5 px-3.5 py-3" style={{ background: surface, color: onPrimary }}>
            <span className="grid size-9 shrink-0 place-items-center overflow-hidden rounded-full bg-white/25">
              {logo ? (
                // eslint-disable-next-line @next/next/no-img-element -- arbitrary https logo supplied by the tenant
                <img src={logo} alt="" referrerPolicy="no-referrer" className="size-full object-cover" />
              ) : (
                <MessageCircle className="size-5" aria-hidden />
              )}
            </span>
            <span className="min-w-0 flex-1">
              <span className="block truncate text-[15px] font-semibold leading-tight">{title}</span>
              <span className="flex items-center gap-1 text-xs opacity-90">
                <span className="size-1.5 rounded-full bg-emerald-400" aria-hidden />
                {copy.online}
              </span>
            </span>
            <X className="size-4 opacity-80" aria-hidden />
          </div>

          <div className="flex flex-col gap-2 p-3 text-sm" style={{ background: tint(primary, 0.94) }}>
            <p className="max-w-[85%] self-start whitespace-pre-wrap break-words rounded-2xl rounded-bl-sm border border-slate-200 bg-white px-3 py-2">
              {greeting}
            </p>
            <p
              className="max-w-[85%] self-end rounded-2xl rounded-br-sm px-3 py-2"
              style={{ background: surface, color: onPrimary }}
            >
              {copy.userMessage}
            </p>
            <p className="max-w-[85%] self-start rounded-2xl rounded-bl-sm border border-slate-200 bg-white px-3 py-2">
              {copy.botReply}
            </p>
            <div className="max-w-[85%] self-start rounded-xl border-2 bg-white p-2.5" style={{ borderColor: accent }}>
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold">{copy.order}</span>
                <span className="rounded-full bg-sky-100 px-2 py-0.5 text-xs font-medium text-sky-900">{copy.shipped}</span>
              </div>
              <p className="mt-1 text-xs text-slate-600">{copy.tracking}</p>
              <span
                className="mt-2 inline-block rounded-lg px-3 py-1.5 text-xs font-semibold"
                style={{ background: primary, color: readableText(primary) }}
              >
                {copy.track}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2 border-t border-slate-200 bg-white p-2.5">
            <span className="flex-1 rounded-lg border border-slate-300 px-2.5 py-2 text-sm text-slate-500">
              {copy.placeholder}
            </span>
            <span
              className="inline-flex items-center gap-1 rounded-lg px-3 py-2 text-sm font-semibold"
              style={{ background: accent, color: onAccent }}
            >
              <Send className="size-3.5" aria-hidden />
              {copy.send}
            </span>
          </div>
        </div>

        <span
          className={cn(
            "inline-flex h-14 min-w-14 items-center justify-center gap-2.5 rounded-full shadow-lg",
            label ? "px-5" : "",
            mirrored ? "self-start" : "self-end",
          )}
          style={{ background: surface, color: onPrimary }}
        >
          <MessageCircle className="size-6" aria-hidden />
          {label ? <span className="max-w-[12rem] truncate text-[15px] font-semibold">{label}</span> : null}
        </span>
      </div>
    </div>
  )
}
