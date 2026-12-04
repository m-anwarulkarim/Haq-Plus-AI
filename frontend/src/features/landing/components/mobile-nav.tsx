"use client"

import Link from "next/link"
import { MenuIcon, XIcon } from "lucide-react"

import { Sheet, SheetClose, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet"
import { buttonVariants } from "@/components/ui/button"
import { cn } from "cn"

import type { LandingContent } from "../content/types"
import { LangSwitch } from "./lang-switch"

/** The only client island on the landing page: the mobile navigation sheet. */
export function MobileNav({ content }: { content: LandingContent }) {
  const linkClass =
    "flex min-h-12 items-center rounded-xl px-3 text-lg font-medium text-hq-ink outline-none hover:bg-hq-paper-2 focus-visible:ring-2 focus-visible:ring-hq-accent"
  return (
    <Sheet>
      <SheetTrigger
        aria-label={content.a11y.openMenu}
        className="inline-flex size-11 items-center justify-center rounded-xl border border-hq-line bg-hq-card text-hq-ink outline-none hover:bg-hq-paper-2 focus-visible:ring-2 focus-visible:ring-hq-accent lg:hidden"
      >
        <MenuIcon className="size-5" aria-hidden />
      </SheetTrigger>
      <SheetContent side="right" showCloseButton={false} className="w-[86%] max-w-sm !bg-hq-paper p-0 text-hq-body">
        <SheetHeader className="flex-row items-center justify-between border-b border-hq-line p-4 pl-5">
          <SheetTitle className="font-hq-display text-xl text-hq-ink">{content.a11y.menuTitle}</SheetTitle>
          <SheetClose
            aria-label={content.a11y.closeMenu}
            className="inline-flex size-11 items-center justify-center rounded-xl text-hq-ink outline-none hover:bg-hq-paper-2 focus-visible:ring-2 focus-visible:ring-hq-accent"
          >
            <XIcon className="size-5" aria-hidden />
          </SheetClose>
          <SheetDescription className="sr-only">{content.a11y.menuDescription}</SheetDescription>
        </SheetHeader>
        <nav aria-label={content.a11y.mainNav} className="flex flex-col gap-1 px-3">
          {content.nav.map((item) => (
            <SheetClose key={item.href} render={<a href={item.href} />} className={linkClass}>
              {item.label}
            </SheetClose>
          ))}
        </nav>
        <div className="mt-auto flex flex-col gap-3 border-t border-hq-line p-5">
          <LangSwitch content={content} className="self-start" />
          <Link href="/login" className={cn(buttonVariants({ variant: "outline" }), "h-12 rounded-xl border-hq-ink/30 bg-transparent text-base text-hq-ink hover:bg-hq-paper-2")}>
            {content.header.signIn}
          </Link>
          <Link href="/login" className={cn(buttonVariants(), "h-12 rounded-xl bg-hq-accent text-base font-semibold text-hq-ink hover:bg-hq-accent/90")}>
            {content.header.cta}
          </Link>
        </div>
      </SheetContent>
    </Sheet>
  )
}
