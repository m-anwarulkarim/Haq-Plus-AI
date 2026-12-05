/**
 * Pure colour helpers for the chat widget.
 *
 * IMPORTANT: `frontend/public/widget.js` mirrors these functions by hand (it must stay
 * dependency-free). Keep `isHex`, `readableText`, `shiftColor`, `gradientCss` and `tint` in sync.
 */

export const HEX_COLOR = /^#[0-9a-fA-F]{6}$/

export const DEFAULT_PRIMARY = "#1d4ed8"
export const DEFAULT_ACCENT = "#f59e0b"
export const TEXT_LIGHT = "#ffffff"
export const TEXT_DARK = "#111827"
export const MIN_CONTRAST = 4.5

type Rgb = readonly [number, number, number]

export function isHex(value: string): boolean {
  return HEX_COLOR.test(value)
}

export function hexToRgb(hex: string): Rgb {
  const n = parseInt(hex.slice(1), 16)
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
}

function channelHex(value: number): string {
  return Math.round(Math.min(255, Math.max(0, value))).toString(16).padStart(2, "0")
}

export function rgbToHex([r, g, b]: Rgb): string {
  return `#${channelHex(r)}${channelHex(g)}${channelHex(b)}`
}

function luminance(hex: string): number {
  const [r, g, b] = hexToRgb(hex).map((channel) => {
    const c = channel / 255
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

export function contrastRatio(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x)
  return (hi + 0.05) / (lo + 0.05)
}

/** White or near-black text, whichever reads better on `background`. */
export function readableText(background: string): string {
  return contrastRatio(background, TEXT_LIGHT) >= contrastRatio(background, TEXT_DARK) ? TEXT_LIGHT : TEXT_DARK
}

function rgbToHsl([r, g, b]: Rgb): [number, number, number] {
  const [rn, gn, bn] = [r / 255, g / 255, b / 255]
  const max = Math.max(rn, gn, bn)
  const min = Math.min(rn, gn, bn)
  const l = (max + min) / 2
  if (max === min) return [0, 0, l]
  const d = max - min
  const s = l > 0.5 ? d / (2 - max - min) : d / (max + min)
  let h = max === rn ? (gn - bn) / d + (gn < bn ? 6 : 0) : max === gn ? (bn - rn) / d + 2 : (rn - gn) / d + 4
  h *= 60
  return [h, s, l]
}

function hslToRgb(h: number, s: number, l: number): Rgb {
  const k = (n: number) => (n + h / 30) % 12
  const a = s * Math.min(l, 1 - l)
  const f = (n: number) => l - a * Math.max(-1, Math.min(k(n) - 3, Math.min(9 - k(n), 1)))
  return [f(0) * 255, f(8) * 255, f(4) * 255]
}

const HUE_SHIFT = 24
const LIGHTNESS_STEP = 0.02
const MAX_ADJUST_STEPS = 20

/**
 * The far end of the gradient: `hex` rotated by 24 degrees of hue and a touch lighter, then nudged
 * (darker for white text, lighter for dark text) until the text colour chosen for `hex`
 * stays readable on it. One text colour therefore works across the whole gradient.
 */
export function shiftColor(hex: string): string {
  const text = readableText(hex)
  const [h, s, l] = rgbToHsl(hexToRgb(hex))
  const direction = text === TEXT_LIGHT ? -1 : 1
  let lightness = Math.min(0.92, l + 0.05)
  let end = rgbToHex(hslToRgb((h + HUE_SHIFT) % 360, Math.min(1, s * 1.05), lightness))
  for (let step = 0; step < MAX_ADJUST_STEPS && contrastRatio(end, text) < MIN_CONTRAST; step += 1) {
    lightness = Math.min(0.95, Math.max(0.05, lightness + direction * LIGHTNESS_STEP))
    end = rgbToHex(hslToRgb((h + HUE_SHIFT) % 360, Math.min(1, s * 1.05), lightness))
  }
  return end
}

export function gradientCss(primary: string): string {
  return `linear-gradient(135deg, ${primary}, ${shiftColor(primary)})`
}

/** Pale tint of `hex` (mixed with white), used behind the conversation. */
export function tint(hex: string, amount: number): string {
  const [r, g, b] = hexToRgb(hex)
  return rgbToHex([r + (255 - r) * amount, g + (255 - g) * amount, b + (255 - b) * amount])
}

/** Contrast of white text on `hex`, or null when `hex` is not a valid colour. */
export function whiteContrast(hex: string): number | null {
  return isHex(hex) ? contrastRatio(hex, TEXT_LIGHT) : null
}

export function isLowWhiteContrast(hex: string): boolean {
  const ratio = whiteContrast(hex)
  return ratio !== null && ratio < MIN_CONTRAST
}
