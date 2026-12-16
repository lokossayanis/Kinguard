import type { IncidentType } from "@/lib/api/types";

/** Shape of the page texts. Both languages must fill every key: TypeScript enforces it. */
export interface Messages {
  langName: string;
  brand: string;
  switchTo: string;
  expired: { title: string; body: string };
  notFound: { title: string; body: string };
  unavailable: { title: string; body: string };
  home: { title: string; body: string; report: string; dispatch: string };
  /** Short noun for each incident type, as on the type buttons and the map. */
  incidentTypes: Record<IncidentType, string>;
  /** Witness PWA "Report an emergency" (#67). */
  report: ReportMessages;
}

export interface ReportMessages {
  title: string;
  intro: string;
  demoMode: string;
  callFirst: string;
  stepWhat: string;
  stepWhere: string;
  locating: string;
  located: string; // "{accuracy}" is replaced
  imprecise: string;
  denied: string;
  unavailableGps: string;
  insecure: string;
  pinHelp: string;
  pinPlaced: string; // "{accuracy}"
  movePin: string;
  useGps: string;
  mapLabel: string;
  landmarkLabel: string;
  landmarkHint: string;
  victimLabel: string;
  send: string;
  sending: string;
  needPosition: string;
  change: string;
  sentTitle: string;
  sentReported: string;
  sentConfirmed: string;
  sentNext: string;
  witnesses: string; // "{n}"
  pendingTitle: string;
  pendingBody: string;
  retry: string;
  rateLimited: string;
  rejected: string;
  another: string;
  install: string;
}
