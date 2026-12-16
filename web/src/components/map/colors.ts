/** Leaflet draws SVG with plain color values: read them from tokens.css at runtime. */
export function cssColor(name: string, fallback: string): string {
  if (typeof window === "undefined") return fallback;
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback;
}
