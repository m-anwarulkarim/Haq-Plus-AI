import { ImageOff } from "lucide-react"

type ProductThumbProps = {
  imageUrl: string | null
  name: string
  size?: "sm" | "lg"
}

export function ProductThumb({ imageUrl, name, size = "sm" }: ProductThumbProps) {
  const box = size === "sm" ? "size-9" : "size-40"
  if (!imageUrl) {
    return (
      <span
        className={`flex ${box} items-center justify-center rounded-md bg-muted text-muted-foreground`}
        role="img"
        aria-label="No image"
      >
        <ImageOff className="size-4" aria-hidden />
      </span>
    )
  }
  return (
    // Store images come from arbitrary hosts, so next/image is not used.
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={imageUrl}
      alt={name}
      loading="lazy"
      referrerPolicy="no-referrer"
      className={`${box} rounded-md border object-cover`}
    />
  )
}
