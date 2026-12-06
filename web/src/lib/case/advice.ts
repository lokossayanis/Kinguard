/** Which advice the trusted person gets, from the signals seen in the case. */
import type { CaseDetail, Signal } from "../api/types";
import type { Messages } from "../i18n";

export type Advice = [title: string, detail: string];

// Most specific first: an unlock fee or a reversal request is what the relative is
// about to pay right now, so it comes right after "call them".
const SIGNAL_ORDER: Signal[] = [
  "unlock_fee",
  "reversal_request",
  "credential_request",
  "impersonation",
  "secrecy_request",
];

export function caseSignals(detail: CaseDetail): Set<string> {
  return new Set(detail.timeline.flatMap((item) => item.signals));
}

export function adviceFor(detail: CaseDetail, t: Messages): Advice[] {
  const seen = caseSignals(detail);
  const specific = SIGNAL_ORDER.filter((s) => seen.has(s)).flatMap((s) => {
    const advice = t.adviceBySignal[s];
    return advice ? [advice] : [];
  });
  const { call, noMoney, noBlame } = t.adviceAlways;
  return [call, ...specific, noMoney, noBlame];
}
