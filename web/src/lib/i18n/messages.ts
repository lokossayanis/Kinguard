/** Shape of the page texts. Both languages must fill every key: TypeScript enforces it. */
import type { AlertLevel, Channel, ItemStage, LinkReason, Signal } from "../api/types";

export interface Messages {
  langName: string;
  brand: string;
  switchTo: string;
  headline: Record<AlertLevel, string>;
  intro: (items: number, channels: string, days: number) => string;
  /** Only for warn_user and alert_trusted: a low-risk case is not "the usual path". */
  scamPath: string;
  privacy: string;
  riskLabel: (risk: number) => string;
  fastPath: string;
  adviceTitle: string;
  adviceAlways: { call: [string, string]; noMoney: [string, string]; noBlame: [string, string] };
  adviceBySignal: Partial<Record<Signal, [string, string]>>;
  adviceIfPaid: [string, string];
  stagesTitle: string;
  stageNow: string;
  stage: Record<ItemStage, string>;
  timelineTitle: string;
  timelineHint: string;
  channel: Record<Channel, string>;
  signal: Record<Signal, string>;
  linkedBy: string;
  link: Record<LinkReason, string>;
  unknown: string;
  expiresAt: (when: string) => string;
  timesIn: (zone: string) => string;
  expired: { title: string; body: string };
  notFound: { title: string; body: string };
  unavailable: { title: string; body: string };
  home: { title: string; body: string };
}
