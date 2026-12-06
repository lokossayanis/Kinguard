import type { NextConfig } from "next";

// The case link carries its secret token in the URL. Every header below exists to keep
// that token, and the case behind it, from leaking out of the trusted person's browser.
const securityHeaders = [
  // Without this, clicking any outbound link would send the full URL (token included)
  // to the next site in the Referer header.
  { key: "Referrer-Policy", value: "no-referrer" },
  // A shared phone or a proxy must not keep a copy of someone's case.
  { key: "Cache-Control", value: "private, no-store" },
  // Case links must never end up in a search engine.
  { key: "X-Robots-Tag", value: "noindex, nofollow" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
];

const config: NextConfig = {
  poweredByHeader: false,
  reactStrictMode: true,
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
};

export default config;
