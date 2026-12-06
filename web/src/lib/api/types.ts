/**
 * Contract of `GET /share/{token}` (backend, #36): the case behind a trusted-person link.
 * `case` has the exact shape of `GET /cases/{id}` (backend/app/ingest/cases.py): enums,
 * ids, counts and timestamps only. No message text ever reaches this page.
 *
 * Enum unions list the values known today; the server may add some later, so the page
 * treats any other string as "unknown" instead of crashing (see lib/i18n).
 */

export const STAGES = ["contact", "trust", "isolation", "urgency", "payment"] as const;
export type Stage = (typeof STAGES)[number];
/** A single message may carry no stage at all; a case always has one. */
export type ItemStage = Stage | "none";

export type AlertLevel = "none" | "watch" | "warn_user" | "alert_trusted";

export type Signal =
  | "unrealistic_offer"
  | "impersonation"
  | "off_platform_move"
  | "secrecy_request"
  | "urgency"
  | "threat"
  | "payment_request"
  | "unlock_fee"
  | "reversal_request"
  | "credential_request";

export type Channel =
  | "sms"
  | "whatsapp_notification"
  | "telegram_notification"
  | "messenger_notification"
  | "manual_share";

/** Why the engine attached a message to the case: an entity kind or a link kind. */
export type LinkReason =
  | "phone"
  | "wallet"
  | "url"
  | "domain"
  | "amount"
  | "sender"
  | "conversation"
  | "similarity"
  | "new_case";

export interface TimelineItem {
  item_id: string;
  channel: Channel | (string & {});
  at: string;
  stage: ItemStage | (string & {});
  signals: (Signal | (string & {}))[];
  linked_by: (LinkReason | (string & {}))[];
}

export interface CaseEvent {
  at: string;
  item_id: string | null;
  kind: string;
  data: Record<string, unknown>;
}

export interface CaseDetail {
  case_id: string;
  stage: Stage | (string & {});
  level: AlertLevel | (string & {});
  risk: number;
  channels: string[];
  items: number;
  fast_path: boolean;
  opened_at: string;
  updated_at: string;
  merged_into: string | null;
  timeline: TimelineItem[];
  events: CaseEvent[];
}

export interface SharedCase {
  case: CaseDetail;
  /** The link stops working at this instant (72 h after the alert). */
  expires_at: string;
  /** IANA zone of the protected user (from their country), to show their local times. */
  time_zone: string;
}

/** Error envelope of the backend: `{"error": {"code", "message"}}`. */
export interface ApiErrorBody {
  error?: { code?: string; message?: string };
}
