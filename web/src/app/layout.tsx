import type { Metadata, Viewport } from "next";
import { Geist, Instrument_Serif } from "next/font/google";
import type { ReactNode } from "react";
import "@/styles/globals.css";

// Self-hosted at build time by next/font: no request to a font CDN from the reader.
const geist = Geist({ subsets: ["latin"], variable: "--font-geist", display: "swap" });
const instrument = Instrument_Serif({
  subsets: ["latin"],
  weight: "400",
  style: ["normal", "italic"],
  variable: "--font-instrument",
  display: "swap",
});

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
  themeColor: "#070a09", // = --c-bg: the browser bar cannot read CSS variables
};

export default function RootLayout({ children }: { children: ReactNode }) {
  // French by default (first market); each page sets `lang` on its <main> once it
  // knows the reader's language, which screen readers honor.
  return (
    <html lang="fr" className={`${geist.variable} ${instrument.variable}`}>
      <body>{children}</body>
    </html>
  );
}
