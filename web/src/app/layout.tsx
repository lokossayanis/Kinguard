import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import "@/styles/globals.css";

export const metadata: Metadata = {
  title: "KinGuard",
  description: "KinGuard: confirmed and located emergencies.",
  // Dispatch and shared pages are private by construction; nothing here should be indexed.
  robots: { index: false, follow: false },
  referrer: "no-referrer",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#0f6b4f", // = --c-primary: the browser bar cannot read CSS variables
};

export default function RootLayout({ children }: { children: ReactNode }) {
  // French by default (first market); each page sets `lang` on its <main> once it
  // knows the reader's language, which screen readers honor.
  return (
    <html lang="fr">
      <body>{children}</body>
    </html>
  );
}
