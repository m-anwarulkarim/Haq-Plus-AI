import { LandingRoot } from "@/features/landing/components/landing-root"
import { hindSiliguri } from "@/features/landing/lib/fonts-bn"

import "../../globals.css"

export default function BanglaLandingLayout({ children }: { children: React.ReactNode }) {
  return (
    <LandingRoot locale="bn" fontClassName={hindSiliguri.variable}>
      {children}
    </LandingRoot>
  )
}
