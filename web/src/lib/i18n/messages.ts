import type { DismissReason, IncidentState, IncidentType, PositionSource } from "@/lib/api/types";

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
  /** Incident states, as badges. */
  states: Record<IncidentState, string>;
  /** Where a position comes from, as shown next to it. */
  sources: Record<PositionSource, string>;
  /** Dispatch console (#66). */
  dispatch: DispatchMessages;
  /** Pre-alert sheet and relative link, /i/{token} (#68). */
  share: ShareMessages;
  /** Buyer view for a partner fleet or its insurer (#70). */
  fleet: FleetMessages;
  /** Landing page, / (Dec 17 redesign). */
  landing: LandingMessages;
  /** What KinGuard does with personal data, /privacy (#73). */
  privacy: PrivacyMessages;
}

/** Keep in step with docs/privacy.md: every promise here is kept somewhere in the code. */
export interface PrivacyMessages {
  /** Link to the page, e.g. in a footer. */
  link: string;
  title: string;
  lead: string;
  updated: string;
  sections: { title: string; items: string[] }[];
  contactTitle: string;
  controller: string;
  contact: string; // followed by the contact link
  contactMissing: string;
  authority: string;
}

export interface LandingMessages {
  nav: { how: string; doors: string; report: string };
  eyebrow: string;
  /** Hero title in three lines; the last one is set in the serif italic accent. */
  title: [string, string, string];
  lead: string;
  ctaHow: string;
  call: string; // "{number}" is replaced by a tel: link
  scrollHint: string;
  /** Captions that follow the background video as the page scrolls. */
  captions: [string, string, string];
  howEyebrow: string;
  howTitle: string;
  steps: { title: string; body: string }[];
  sceneLabel: string;
  doorsTitle: string;
  doors: { tag: string; title: string; body: string; cta: string }[];
  principles: string[];
  finalTitle: string;
  finalBody: string;
  footer: string;
}

export interface FleetMessages {
  title: string;
  loginBody: string;
  notBuyerTitle: string;
  notBuyerBody: string; // "{device}"
  demo: string;
  devices: string; // "{n}"
  from: string;
  to: string;
  apply: string;
  export: string;
  total: string;
  confirmed: string;
  victims: string;
  medianConfirm: string;
  medianAssign: string;
  medianArrive: string;
  medianNote: string;
  tableCaption: string; // "{from}", "{to}"
  colDate: string;
  colType: string;
  colInvolvement: string;
  colState: string;
  colConfirm: string;
  colAssign: string;
  colArrive: string;
  involvement: Record<"witness" | "victim" | "both", string>;
  empty: string;
  privacy: string;
}

export interface ShareMessages {
  facilityKicker: string;
  relativeKicker: string;
  /** Headline per state: "{type}" is replaced. */
  headline: Record<"reported" | "confirmed" | "assigned" | "en_route" | "arrived" | "closed" | "dismissed", string>;
  etaFacility: string; // "{time}", "{in}"
  etaRelative: string; // "{time}", "{in}"
  etaPassed: string;
  what: string;
  where: string;
  when: string;
  victimReported: string;
  witnesses: string; // "{n}"
  landmark: string;
  savedPlace: string; // "{label}"
  accuracy: string; // "{m}", "{source}"
  openMap: string;
  reportedAt: string; // "{time}"
  confirmedAt: string; // "{time}"
  updatedAt: string; // "{time}"
  unit: string; // "{unit}"
  facility: string; // "{facility}"
  sheetTitle: string;
  sheetNote: string;
  bloodGroup: string;
  pregnancy: string;
  pregnancyWeeks: string; // "{n}"
  conditions: string;
  allergies: string;
  medications: string;
  none: string;
  relativeAdvice: string;
  readOnly: string; // "{time}"
  autoRefresh: string;
  mapLabel: string;
}

export interface DispatchMessages {
  title: string;
  loginTitle: string;
  loginBody: string;
  codeLabel: string;
  pair: string;
  badCode: string;
  rateLimited: string;
  signedOut: string;
  notDispatcherTitle: string;
  notDispatcherBody: string; // "{device}"
  retry: string;
  signOut: string;
  unavailable: string;
  stale: string; // "{age}"
  updated: string; // "{age}"
  openIncidents: string; // "{n}"
  empty: string;
  legendReported: string;
  legendConfirmed: string;
  legendUnit: string;
  legendUnitBusy: string;
  mapLabel: string;
  pickIncident: string;
  sinceReport: string;
  witnesses: string; // "{n}"
  victim: string;
  timers: string;
  toConfirm: string;
  toAssign: string;
  toArrive: string;
  reports: string;
  witness: string;
  victimRole: string;
  accuracy: string; // "{m}"
  savedPlace: string; // "{label}"
  landmark: string;
  received: string; // "{ago}"
  liveUpdate: string;
  gapTitle: string;
  gapBody: string; // "{label}", "{d}", "{source}"
  gapUpdate: string;
  confirm: string;
  dismiss: string;
  dismissConfirm: string;
  dismissAs: Record<DismissReason, string>;
  assignTitle: string;
  assign: string;
  reassign: string;
  noUnit: string;
  eta: string; // "{d}", "{eta}"
  etaNote: string;
  assigned: string; // "{unit}"
  next: Record<"en_route" | "arrived" | "closed", string>;
  conflict: string;
  units: string;
  unitFree: string;
  unitBusy: string;
  unitNoPosition: string;
  newIncident: string;
  cancel: string;
  back: string;
  facilityTitle: string;
  facilityBody: string;
  facilityCreate: string;
  facilityLabel: string;
  facilityCopy: string;
  facilityCopied: string;
  facilityOpen: string;
  facilityExpires: string; // "{at}"
}

export interface ReportMessages {
  title: string;
  intro: string;
  /** Shown before the browser asks for the position. */
  privacyNotice: string;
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
