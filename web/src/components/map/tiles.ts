/**
 * Map tiles: OpenStreetMap's standard layer, no key, attribution shown on every map.
 * Fine for a demo under the OSMF tile usage policy (light use, attribution, a valid
 * referrer); a real deployment switches to a paid OSM-based provider by changing this URL.
 *
 * The site sends `Referrer-Policy: no-referrer` so that tokens in URLs never leak; the
 * OSM servers refuse tile requests without a referrer, so tiles alone send the origin
 * (never the path, so never a token).
 */
export const TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
export const TILE_ATTRIBUTION =
  '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>';
export const TILE_REFERRER_POLICY = "origin" as const;
export const TILE_MAX_ZOOM = 19;
