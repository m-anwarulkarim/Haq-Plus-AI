import type { LandingContent } from "./types"

export const en: LandingContent = {
  locale: "en",
  path: "/",
  meta: {
    title: "HaqPlus AI: an AI shopping assistant that takes orders on your website",
    description:
      "Connect your store's API, add one line of code, and an AI assistant answers your customers in Bangla and English, shows real prices, and places orders only after the customer confirms.",
    ogTitle: "HaqPlus AI: an AI shopping assistant that takes orders on your website",
    ogDescription:
      "Connect your store, embed one script tag, and let an assistant take confirmed orders in Bangla and English. You watch everything in your dashboard.",
    siteName: "HaqPlus AI",
    ogLocale: "en_US",
  },
  a11y: {
    skip: "Skip to main content",
    mainNav: "Main navigation",
    footerNav: "Footer navigation",
    openMenu: "Open menu",
    closeMenu: "Close menu",
    menuTitle: "Menu",
    menuDescription: "Site navigation and language",
    languageSwitchLabel: "Language",
    illustrative: "Illustrative interface mock-up, not real customer data",
  },
  nav: [
    { label: "How it works", href: "#how-it-works" },
    { label: "Features", href: "#features" },
    { label: "Security", href: "#security" },
    { label: "FAQ", href: "#faq" },
  ],
  header: { signIn: "Sign in", cta: "Get started" },
  lang: {
    en: { label: "English", short: "EN", href: "/" },
    bn: { label: "বাংলা", short: "বাংলা", href: "/bn" },
  },
  hero: {
    eyebrow: "AI shopping assistant for online stores",
    titleLead: "Let your website take orders",
    titleAccent: "while you run the business.",
    sub: "HaqPlus AI connects to your store's own data and answers your customers in Bangla and English. It shows real products at your real prices, and places an order only after the customer says yes.",
    primary: "Get started",
    secondary: "See how it works",
    trust: [
      "Works with your existing store API",
      "Bangla & English",
      "Orders confirmed by the customer",
    ],
    mock: {
      widgetTitle: "Shop assistant",
      widgetStatus: "Online",
      langToggle: ["EN", "BN"],
      chat: [
        { kind: "customer", text: "Do you have a cotton t-shirt in size M?" },
        {
          kind: "options",
          items: [
            { name: "Cotton T-Shirt, white", price: "৳ 650", note: "M in stock" },
            { name: "Cotton T-Shirt, navy", price: "৳ 650", note: "M in stock" },
          ],
        },
        { kind: "customer", text: "The navy one. Send it to my address." },
        {
          kind: "summary",
          title: "Order summary",
          rows: [
            { label: "Cotton T-Shirt, navy, M × 1", value: "৳ 650" },
            { label: "Delivery to", value: "Address you gave" },
          ],
          totalLabel: "Total",
          total: "৳ 650",
          confirmHint: "Shall I place this order?",
        },
        { kind: "customer", text: "Yes, confirm." },
      ],
      confirmButton: "Order placed",
      inputPlaceholder: "Type a message",
      dash: {
        title: "Dashboard",
        orders: "Orders",
        sales: "Sales",
        caption: "Example data",
      },
      badge: "Illustrative",
    },
  },
  how: {
    id: "how-it-works",
    eyebrow: "How it works",
    title: "Live in three steps, no rebuild of your store",
    sub: "You keep storing your data the way you do today. HaqPlus AI adapts to it.",
    steps: [
      {
        n: "1",
        title: "Connect your store",
        body: "Point HaqPlus AI at your store's API, or upload a CSV, JSON or XML file. Map the fields, test the connection and preview the result.",
      },
      {
        n: "2",
        title: "Add one line of code",
        body: "Paste a single script tag into your website. The chat widget appears, with an English and Bangla interface.",
        code: '<script src="…/widget.js"></script>',
      },
      {
        n: "3",
        title: "The assistant takes orders",
        body: "Customers browse and order in chat. You watch sales, orders, problems and conversations in your dashboard.",
      },
    ],
  },
  features: {
    id: "features",
    eyebrow: "What it does",
    title: "Everything between “do you have this?” and “order placed”",
    sub: "Built around how shops actually sell in chat, and kept honest about prices.",
    items: [
      {
        id: "orders",
        title: "Takes the order in chat",
        body: "Finds the product, asks for name, phone and address, shows a summary with the total, and places the order only after a clear confirmation. Prices always come from your own catalog, never invented by the AI.",
        size: "wide",
      },
      {
        id: "photo",
        title: "Search by photo",
        body: "A customer uploads a picture and the assistant finds visually similar products from your catalog.",
        size: "base",
      },
      {
        id: "bilingual",
        title: "Bangla and English",
        body: "Conversations work in both languages, and the widget itself switches between an English and a Bangla interface.",
        size: "base",
      },
      {
        id: "api",
        title: "Connect almost any API",
        body: "JSON, CSV or XML, with field mapping, pagination and a test-connection preview. An AI-assisted mapping suggestion is always confirmed by a person. File import is there too.",
        size: "base",
      },
      {
        id: "track",
        title: "Order tracking questions",
        body: "“Where is my order?” gets an answer only after the customer proves who they are with the phone number or email on the order. Wrong guesses are locked out and address details are masked.",
        size: "tall",
      },
      {
        id: "fresh",
        title: "Always-fresh data",
        body: "Scheduled automatic sync, plus signed webhooks so price and stock changes arrive instantly. Before confirming an order it can check price and stock live with your store. Failed hand-offs are retried automatically, and manually when you want.",
        size: "wide",
      },
      {
        id: "dashboard",
        title: "A dashboard for the owner",
        body: "Sales, orders, top products and categories, problems and failed orders, fulfilment status and conversations, plus integration settings and your embed code.",
        size: "base",
      },
      {
        id: "catalog",
        title: "Understands the whole catalog",
        body: "Categories, variants such as size and colour, stock, brands, SKUs and tags.",
        size: "base",
      },
    ],
    photoMock: {
      label: "Similar products",
      matches: ["Running Shoes", "Canvas Sneakers", "Trail Shoes"],
    },
    trackMock: {
      ask: "Where is my order?",
      verify: "Verify with the phone or email on the order",
      masked: "Address: ••••• Road, ••••",
    },
  },
  data: {
    eyebrow: "Your data, your way",
    title: "Connects to your data, your way",
    sub: "No migration and no new database. Tell HaqPlus AI where your catalog lives and how its fields are named.",
    formats: [
      { name: "JSON", hint: "API endpoint" },
      { name: "CSV", hint: "File or feed" },
      { name: "XML", hint: "File or feed" },
    ],
    mapping: {
      title: "Field mapping",
      rows: [
        { from: "item_title", to: "name" },
        { from: "sell_price", to: "price" },
        { from: "qty_left", to: "stock" },
      ],
      suggested: "AI suggestion",
      confirm: "Confirmed by you",
      test: "Test connection",
      testOk: "Preview of the first products",
    },
    points: [
      {
        title: "Map, test, confirm",
        body: "Set field mapping and pagination, run a test connection and look at a preview before anything goes live. The AI can suggest a mapping, and a human confirms it.",
      },
      {
        title: "Scheduled sync and signed webhooks",
        body: "Catalog data is synced on a schedule, and signed webhooks deliver price and stock changes the moment they happen.",
      },
      {
        title: "Checked again before an order",
        body: "Before confirming an order, the assistant can check price and stock live with your store. Failed order hand-offs are retried automatically, and you can retry them by hand.",
      },
    ],
  },
  security: {
    id: "security",
    eyebrow: "Control and safety",
    title: "Your customers’ data stays protected, and stays yours",
    sub: "Designed for a multi-tenant platform where every business is kept apart.",
    items: [
      {
        title: "Isolated per business",
        body: "Each business’s data is kept separate from every other business.",
      },
      {
        title: "Encrypted contact details",
        body: "Customer contact details are encrypted at rest. API credentials are hashed or encrypted, and webhooks are signed.",
      },
      {
        title: "Identity before order details",
        body: "Order-tracking answers need proof of the phone number or email on the order. Wrong guesses are locked out and addresses are masked.",
      },
      {
        title: "Retention and erasure",
        body: "Retention periods for customer data, and erasure of customer data when it is due.",
      },
    ],
    operator: {
      title: "Platform controls for the operator",
      body: "Every business can be suspended, edited and audited through an audit log, and each one can have its own assistant instructions.",
      chips: ["Suspend", "Edit", "Audit log", "Assistant instructions"],
    },
  },
  next: {
    eyebrow: "Coming next",
    title: "On the roadmap, not available yet",
    sub: "We list these so you know what is planned. None of them can be used today.",
    badge: "Coming next",
    items: [
      {
        title: "Voice calling",
        body: "Phone calls answered by the assistant.",
      },
      {
        title: "WooCommerce connector",
        body: "One-click connection for WooCommerce stores.",
      },
      {
        title: "Shopify connector",
        body: "One-click connection for Shopify stores.",
      },
    ],
    note: "Until then, connect any of these stores through their API or a file import.",
  },
  faq: {
    id: "faq",
    eyebrow: "FAQ",
    title: "Questions owners ask first",
    items: [
      {
        q: "What is HaqPlus AI?",
        a: "A multi-tenant SaaS. You connect your own store or website API, and an AI shopping assistant, embedded as a chat widget with one script tag, helps your customers on your website: finding products, answering questions and taking orders.",
      },
      {
        q: "Do I need to change my website or database?",
        a: "No. HaqPlus AI connects to your store’s existing API in almost any shape (JSON, CSV or XML) with field mapping and pagination, or imports a file. You do not need to change how you store data.",
      },
      {
        q: "Which languages does it speak?",
        a: "Bangla and English. Conversations work in both, and the widget has an English and a Bangla interface.",
      },
      {
        q: "How are prices kept correct?",
        a: "Prices always come from your own catalog data, never invented by the AI. Data is synced on a schedule, signed webhooks deliver price and stock changes instantly, and before confirming an order the assistant can check price and stock live with your store.",
      },
      {
        q: "What data is stored about my customers?",
        a: "Customer contact details are encrypted at rest. Each business’s data is isolated from others, and there are retention periods and erasure of customer data. API credentials are hashed or encrypted.",
      },
      {
        q: "Can I stop or suspend it?",
        a: "Yes. A business can be suspended from the platform’s operator controls, and every change is recorded in an audit log.",
      },
      {
        q: "Which data formats are supported?",
        a: "JSON, CSV and XML, either from your API or as a file import. You map the fields, set pagination and test the connection with a preview before going live.",
      },
      {
        q: "What is not available yet?",
        a: "Voice calling (phone calls answered by the assistant) and one-click WooCommerce and Shopify connectors are planned, not available today.",
      },
    ],
  },
  cta: {
    title: "Give your website an assistant that closes the order",
    body: "Connect your store, paste one line of code, and let customers order in chat while you follow everything from your dashboard.",
    primary: "Get started",
    facts: [
      "Bangla & English",
      "Prices from your own catalog",
      "Orders placed only after confirmation",
    ],
  },
  footer: {
    tagline: "An AI shopping assistant that takes confirmed orders on your website.",
    rights: "HaqPlus AI. All rights reserved.",
    product: "Product",
    account: "Account",
  },
  jsonLd: {
    description:
      "A multi-tenant SaaS with an embeddable AI shopping assistant that helps a business's customers find products and place confirmed orders in Bangla and English.",
  },
}
