export type PreviewLang = "en" | "bn"

/** Sample strings for the preview; they mirror the built-in texts of `public/widget.js`. */
export const PREVIEW_COPY: Record<
  PreviewLang,
  {
    online: string
    placeholder: string
    send: string
    userMessage: string
    botReply: string
    order: string
    shipped: string
    track: string
    tracking: string
    defaultTitle: string
  }
> = {
  en: {
    online: "Online",
    placeholder: "Type your message...",
    send: "Send",
    userMessage: "I'd like the blue cotton shirt, size M.",
    botReply: "Great choice! I have placed your order.",
    order: "Order #1028",
    shipped: "Shipped",
    track: "Track order",
    tracking: "Tracking BD-48213",
    defaultTitle: "Shopping assistant",
  },
  bn: {
    online: "অনলাইন",
    placeholder: "আপনার বার্তা লিখুন...",
    send: "পাঠান",
    userMessage: "আমি নীল কটন শার্ট, সাইজ M নিতে চাই।",
    botReply: "চমৎকার পছন্দ! আপনার অর্ডার দেওয়া হয়েছে।",
    order: "অর্ডার #১০২৮",
    shipped: "পাঠানো হয়েছে",
    track: "অর্ডার ট্র্যাক করুন",
    tracking: "ট্র্যাকিং BD-48213",
    defaultTitle: "শপিং সহকারী",
  },
}
