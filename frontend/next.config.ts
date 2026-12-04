import type { NextConfig } from "next";

// The dashboard must never be framed. The widget script is loaded cross-origin by customer
// sites, so it is excluded from the framing headers.
const dashboardSecurityHeaders = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "same-origin" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Content-Security-Policy", value: "frame-ancestors 'none'" },
  { key: "Strict-Transport-Security", value: "max-age=31536000; includeSubDomains" },
];

const nextConfig: NextConfig = {
  output: "standalone",
  // The in-app guide reads this file at request time; the standalone build must ship it.
  outputFileTracingIncludes: {
    "/settings/guide": ["./content/**/*"],
    "/admin/guide": ["./content/**/*"],
  },
  async headers() {
    return [
      { source: "/((?!widget\\.js).*)", headers: dashboardSecurityHeaders },
      {
        source: "/widget.js",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Cache-Control", value: "public, max-age=300" },
        ],
      },
    ];
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
