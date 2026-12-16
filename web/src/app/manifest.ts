import type { MetadataRoute } from "next";

/**
 * Installable witness PWA (#67): "Add to home screen" opens straight on the report form.
 * Bilingual name: the manifest cannot follow the reader's language.
 */
export default function manifest(): MetadataRoute.Manifest {
  return {
    id: "/report",
    name: "KinGuard — Signaler une urgence",
    short_name: "KinGuard",
    description: "Signaler une urgence localisée / Report a located emergency.",
    start_url: "/report",
    scope: "/",
    display: "standalone",
    orientation: "portrait",
    background_color: "#f7faf8", // = --c-bg
    theme_color: "#0f6b4f", // = --c-primary
    lang: "fr",
    icons: [
      { src: "/icons/icon-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
      { src: "/icons/icon-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
      { src: "/icons/maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
  };
}
