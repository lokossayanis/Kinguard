import type { NextConfig } from "next";

// Shared links (/i/{token}) carry their secret token in the URL. Every header below exists
// to keep that token, and the incident behind it, from leaking out of the reader's browser.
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
  // Geolocation for this site only: the witness page (#67) needs it, no embedded frame does.
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(self)" },
];

// Named nextConfig: Deployxa appends build settings to a variable of that name (#29).
const nextConfig: NextConfig = {
  // The image ships only the files the server uses: a full node_modules put the web over
  // Deployxa's 1 GB disk quota and the site was paused (#29).
  output: "standalone",
  poweredByHeader: false,
  reactStrictMode: true,
  async headers() {
    return [
      { source: "/:path*", headers: securityHeaders },
      // Landing media hold no personal data: let the browser keep them for an hour, or the hero
      // video would download again on every visit. Short enough for a new cut to show up.
      { source: "/media/:path*", headers: [{ key: "Cache-Control", value: "public, max-age=3600, stale-while-revalidate=86400" }] },
      // The service worker must always be fetched fresh, or a fix would never reach phones.
      { source: "/sw.js", headers: [{ key: "Service-Worker-Allowed", value: "/" }] },
    ];
  },
};

export default nextConfig;
