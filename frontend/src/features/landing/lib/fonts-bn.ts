import { Hind_Siliguri } from "next/font/google"

/** Bangla (with Latin fallback glyphs) for the /bn route. */
export const hindSiliguri = Hind_Siliguri({
  subsets: ["bengali", "latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-hind",
  display: "swap",
})
