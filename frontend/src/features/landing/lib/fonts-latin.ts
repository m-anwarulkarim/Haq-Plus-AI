import { Fraunces, Instrument_Sans } from "next/font/google"

/** Display face with character, for headlines and the wordmark. */
export const fraunces = Fraunces({
  subsets: ["latin"],
  variable: "--font-fraunces",
  display: "swap",
  weight: "variable",
  axes: ["opsz"],
})

/** Clean text face for body copy and UI. */
export const instrument = Instrument_Sans({
  subsets: ["latin"],
  variable: "--font-instrument",
  display: "swap",
})
