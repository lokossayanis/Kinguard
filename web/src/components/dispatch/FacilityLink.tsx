"use client";

import { useState } from "react";
import { facilityLinkAction } from "@/app/dispatch/actions";
import { fill, type Lang, type Messages } from "@/lib/i18n";

interface Props {
  incidentId: string;
  lang: Lang;
  t: Messages;
}

/**
 * The dispatcher creates the facility's pre-alert link (#68) and sends it by the channel
 * the emergency room already reads (WhatsApp, SMS, phone). The link is signed, read-only
 * and expires after 72 h; creating another one does not revoke the first.
 */
export function FacilityLink({ incidentId, lang, t }: Props) {
  const d = t.dispatch;
  const [url, setUrl] = useState<string | null>(null);
  const [expiresAt, setExpiresAt] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  async function create() {
    setBusy(true);
    setProblem(null);
    const result = await facilityLinkAction(incidentId);
    setBusy(false);
    if (result.kind === "ok") {
      setUrl(`${window.location.origin}${result.path}`);
      setExpiresAt(result.expiresAt);
      return;
    }
    setProblem(result.kind === "conflict" ? d.conflict : d.unavailable);
  }

  async function copy() {
    if (!url) return;
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
    } catch {
      // Clipboard refused (permissions, insecure context): the field stays selectable.
      setCopied(false);
    }
  }

  return (
    <section className="section" aria-labelledby={`facility-${incidentId}`}>
      <h3 id={`facility-${incidentId}`} className="panel__h3">
        {d.facilityTitle}
      </h3>
      <p className="muted">{d.facilityBody}</p>
      {url ? (
        <>
          <label className="field__label" htmlFor={`facility-url-${incidentId}`}>
            {d.facilityLabel}
          </label>
          <input
            id={`facility-url-${incidentId}`}
            className="field__input"
            readOnly
            value={url}
            onFocus={(e) => e.currentTarget.select()}
          />
          <p className="facts">
            <button type="button" className="btn btn--primary btn--small" onClick={() => void copy()}>
              {copied ? d.facilityCopied : d.facilityCopy}
            </button>
            <a className="btn btn--secondary btn--small" href={url} target="_blank" rel="noreferrer">
              {d.facilityOpen}
            </a>
          </p>
          {expiresAt && (
            <p className="muted">
              {fill(d.facilityExpires, {
                at: new Date(expiresAt).toLocaleString(lang, { dateStyle: "medium", timeStyle: "short" }),
              })}
            </p>
          )}
        </>
      ) : (
        <button type="button" className="btn btn--secondary btn--small" disabled={busy} onClick={() => void create()}>
          {d.facilityCreate}
        </button>
      )}
      {problem && (
        <p className="geo geo--warn" role="alert">
          {problem}
        </p>
      )}
    </section>
  );
}
