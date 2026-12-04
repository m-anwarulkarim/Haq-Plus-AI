import type { LandingContent } from "../content/types"

/** Structured data with only facts we can stand behind: name, description, category. */
export function JsonLd({ content }: { content: LandingContent }) {
  const data = {
    "@context": "https://schema.org",
    "@graph": [
      { "@type": "Organization", name: "HaqPlus AI" },
      {
        "@type": "SoftwareApplication",
        name: "HaqPlus AI",
        description: content.jsonLd.description,
        applicationCategory: "BusinessApplication",
        operatingSystem: "Web",
        inLanguage: ["en", "bn"],
      },
    ],
  }
  // "<" is escaped so the payload can never close the script tag.
  const json = JSON.stringify(data).replace(/</g, "\\u003c")
  return <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: json }} />
}
