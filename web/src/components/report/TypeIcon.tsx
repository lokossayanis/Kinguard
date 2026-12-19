import type { IncidentType } from "@/lib/api/types";

/**
 * One drawn icon per incident type (24 px grid, stroke only, currentColor), so a type is
 * recognised before its label is read. Decorative: the label next to it carries the meaning.
 */
const PATHS: Record<IncidentType, string> = {
  // a car seen from the side, with an impact mark
  road_crash: "M3 15v-3l2-5h9l3 5h2a2 2 0 0 1 2 2v1h-2M3 15h2m4 0h6M7 17a2 2 0 1 0 0-4 2 2 0 0 0 0 4Zm10 0a2 2 0 1 0 0-4 2 2 0 0 0 0 4ZM18 3l1 2m3 0-2 1M15 4l1 2",
  // a baby's head and swaddle
  childbirth: "M12 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm-5 12c0-4 2-9 5-9s5 5 5 9H7Zm3-5h4",
  // a cross in a circle
  injury: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Zm0-13v8m-4-4h8",
  // a flame
  fire: "M12 22c4 0 7-3 7-7 0-4-3-6-4-10-2 2-3 4-3 6-1-1-2-2-2-4-2 2-5 5-5 8 0 4 3 7 7 7Z",
  // waves under a roof line
  flood: "M3 10l9-6 9 6M5 9v4m14-4v4M2 17c2 0 2-1.5 4-1.5S8 17 10 17s2-1.5 4-1.5S16 17 18 17s2-1.5 4-1.5M2 21c2 0 2-1.5 4-1.5S8 21 10 21s2-1.5 4-1.5S16 21 18 21s2-1.5 4-1.5",
  // an exclamation mark in a triangle
  other: "M12 3 2 20h20L12 3Zm0 6v5m0 3v.5",
};

export function TypeIcon({ type }: { type: IncidentType }) {
  return (
    <svg className="type__icon" viewBox="0 0 24 24" width="32" height="32" aria-hidden="true" focusable="false">
      <path d={PATHS[type]} fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
