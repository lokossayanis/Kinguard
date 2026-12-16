"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { PinMap } from "@/components/map/PinMap";
import {
  clearPending,
  clientId,
  loadPending,
  newReportId,
  savePending,
  sendReport,
  type SendResult,
} from "@/lib/api/reports";
import { INCIDENT_TYPES, type IncidentType, type Position, type ReportIn, type ReportOut } from "@/lib/api/types";
import { browserFixSource, formatDistance } from "@/lib/geo";
import { fill, type Lang } from "@/lib/i18n";
import type { ReportMessages } from "@/lib/i18n/messages";
import { TypeIcon } from "./TypeIcon";

/** Stop refining the GPS fix after this long, or once it is this precise. */
const WATCH_MAX_MS = 25_000;
const GOOD_ENOUGH_M = 15;
/** Above this, the fix is shown with a warning and the pin is offered. */
const IMPRECISE_M = 300;
const RETRY_EVERY_MS = 15_000;

type GeoStatus = "idle" | "locating" | "ok" | "denied" | "unavailable" | "insecure";

type Phase =
  | { kind: "form" }
  | { kind: "sending" }
  | { kind: "pending"; report: ReportIn; rateLimited: boolean }
  | { kind: "sent"; out: ReportOut };

interface Props {
  lang: Lang;
  t: ReportMessages;
  typeLabels: Record<IncidentType, string>;
  /** Public API base URL; null = demo mode, nothing leaves the page. */
  apiBase: string | null;
}

export function ReportFlow({ lang, t, typeLabels, apiBase }: Props) {
  const [type, setType] = useState<IncidentType | null>(null);
  const [fix, setFix] = useState<Position | null>(null);
  const [geo, setGeo] = useState<GeoStatus>("idle");
  const [picking, setPicking] = useState(false);
  const [landmark, setLandmark] = useState("");
  const [victim, setVictim] = useState(false);
  const [phase, setPhase] = useState<Phase>({ kind: "form" });
  const [error, setError] = useState<string | null>(null);
  const watchId = useRef<number | null>(null);
  const watchTimer = useRef<number | null>(null);
  const hasFix = useRef(false);
  const whereRef = useRef<HTMLFieldSetElement>(null);
  useEffect(() => {
    hasFix.current = fix !== null;
  }, [fix]);

  const stopWatching = useCallback(() => {
    if (watchId.current !== null) navigator.geolocation.clearWatch(watchId.current);
    if (watchTimer.current !== null) window.clearTimeout(watchTimer.current);
    watchId.current = null;
    watchTimer.current = null;
  }, []);

  /** Watches the position for a few seconds and keeps the most precise fix. */
  const locate = useCallback(() => {
    if (!window.isSecureContext || !("geolocation" in navigator)) {
      setGeo("insecure");
      setPicking(true);
      return;
    }
    stopWatching();
    setGeo("locating");
    setPicking(false);
    watchId.current = navigator.geolocation.watchPosition(
      (p) => {
        const accuracy = Math.max(1, Math.round(p.coords.accuracy));
        setFix((best) => {
          if (best && best.source !== "manual" && best.accuracy_m <= accuracy) return best;
          return {
            lat: p.coords.latitude,
            lon: p.coords.longitude,
            accuracy_m: accuracy,
            source: browserFixSource(accuracy),
            fixed_at: new Date(p.timestamp).toISOString(),
          };
        });
        setGeo("ok");
        if (accuracy <= GOOD_ENOUGH_M) stopWatching();
      },
      (err) => {
        stopWatching();
        // A later update timing out does not undo a fix we already have.
        if (hasFix.current) return;
        setGeo(err.code === err.PERMISSION_DENIED ? "denied" : "unavailable");
        setPicking(true);
      },
      { enableHighAccuracy: true, maximumAge: 30_000, timeout: 20_000 },
    );
    watchTimer.current = window.setTimeout(stopWatching, WATCH_MAX_MS);
  }, [stopWatching]);

  useEffect(() => stopWatching, [stopWatching]);

  const deliver = useCallback(
    async (report: ReportIn) => {
      setPhase({ kind: "sending" });
      setError(null);
      savePending(report);
      const result: SendResult = await sendReport(apiBase, report);
      switch (result.kind) {
        case "ok":
          clearPending();
          setPhase({ kind: "sent", out: result.out });
          return;
        case "offline":
          setPhase({ kind: "pending", report, rateLimited: false });
          return;
        case "rate_limited":
          setPhase({ kind: "pending", report, rateLimited: true });
          return;
        case "rejected":
          // The API will never take this one: drop it and let the witness fix the form.
          clearPending();
          console.warn("report rejected", result.code);
          setError(t.rejected);
          setPhase({ kind: "form" });
      }
    },
    [apiBase, t.rejected],
  );

  // A report left from an earlier visit (page closed while offline) goes first.
  // Deferred out of the effect body: the effect subscribes, the callback updates state.
  useEffect(() => {
    const left = loadPending();
    if (!left) return;
    const timer = window.setTimeout(() => void deliver(left), 0);
    return () => window.clearTimeout(timer);
  }, [deliver]);

  // While a report waits: retry when the network comes back, and every few seconds.
  useEffect(() => {
    if (phase.kind !== "pending") return;
    const report = phase.report;
    const retry = () => void deliver(report);
    window.addEventListener("online", retry);
    const timer = window.setInterval(retry, phase.rateLimited ? RETRY_EVERY_MS * 4 : RETRY_EVERY_MS);
    return () => {
      window.removeEventListener("online", retry);
      window.clearInterval(timer);
    };
  }, [phase, deliver]);

  // Installable PWA: the service worker keeps this page openable without network.
  useEffect(() => {
    if (process.env.NODE_ENV !== "production" || !("serviceWorker" in navigator)) return;
    navigator.serviceWorker.register("/sw.js", { scope: "/", updateViaCache: "none" }).catch(() => {});
  }, []);

  function chooseType(next: IncidentType) {
    setType(next);
    setError(null);
    // The tap is a user gesture: the best moment to ask for the position.
    if (!fix && geo === "idle") locate();
    // On a phone the next step is below the fold: bring it up once it has rendered.
    window.requestAnimationFrame(() => whereRef.current?.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" }));
  }

  function pick(lat: number, lon: number, accuracyM: number) {
    stopWatching();
    setFix({ lat, lon, accuracy_m: accuracyM, source: "manual", fixed_at: new Date().toISOString() });
    setError(null);
  }

  function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!type) return;
    if (!fix) {
      setError(t.needPosition);
      setPicking(true);
      return;
    }
    stopWatching();
    void deliver({
      type,
      position: fix,
      landmark: landmark.trim() || null,
      saved_place: null,
      role: victim ? "victim" : "witness",
      client_report_id: newReportId(),
      client_id: clientId(),
    });
  }

  function restart() {
    setType(null);
    setLandmark("");
    setVictim(false);
    setFix(null);
    setGeo("idle");
    setPicking(false);
    setPhase({ kind: "form" });
  }

  if (phase.kind === "sent") {
    const confirmed = phase.out.incident_state !== "reported";
    return (
      <section className={`callout ${confirmed ? "callout--danger" : "callout--info"} report-done`} role="status">
        <h2 className="callout__title">{t.sentTitle}</h2>
        <p>{confirmed ? t.sentConfirmed : t.sentReported}</p>
        <p>
          <strong>{fill(t.witnesses, { n: phase.out.confirmations })}</strong>
        </p>
        <p>{t.sentNext}</p>
        <p>{t.callFirst}</p>
        <button type="button" className="btn btn--secondary" onClick={restart}>
          {t.another}
        </button>
      </section>
    );
  }

  if (phase.kind === "pending" || phase.kind === "sending") {
    const pending = phase.kind === "pending" ? phase : null;
    return (
      <section className="callout callout--warn report-done" role="status" aria-busy={phase.kind === "sending"}>
        <h2 className="callout__title">{pending ? t.pendingTitle : t.sending}</h2>
        {pending && <p>{pending.rateLimited ? t.rateLimited : t.pendingBody}</p>}
        <p>{t.callFirst}</p>
        {pending && (
          <button type="button" className="btn btn--primary" onClick={() => void deliver(pending.report)}>
            {t.retry}
          </button>
        )}
      </section>
    );
  }

  const accuracyText = fix ? formatDistance(fix.accuracy_m, lang) : "";
  const geoMessage =
    fix?.source === "manual"
      ? fill(t.pinPlaced, { accuracy: accuracyText })
      : geo === "locating" && !fix
        ? t.locating
        : geo === "ok" && fix
          ? fill(t.located, { accuracy: accuracyText })
          : geo === "denied"
            ? t.denied
            : geo === "unavailable"
              ? t.unavailableGps
              : geo === "insecure"
                ? t.insecure
                : null;
  const imprecise = fix !== null && fix.source !== "manual" && fix.accuracy_m > IMPRECISE_M;

  return (
    <form className="report" onSubmit={submit} noValidate>
      <fieldset className="report__step">
        <legend className="section__title">{t.stepWhat}</legend>
        <div className="types" role="radiogroup">
          {INCIDENT_TYPES.map((value) => (
            <label key={value} className={`type${type === value ? " type--on" : ""}`}>
              <input
                type="radio"
                name="type"
                value={value}
                checked={type === value}
                onChange={() => chooseType(value)}
                className="visually-hidden"
              />
              <TypeIcon type={value} />
              <span>{typeLabels[value]}</span>
            </label>
          ))}
        </div>
      </fieldset>

      {type && (
        <fieldset className="report__step" ref={whereRef}>
          <legend className="section__title">{t.stepWhere}</legend>
          {geoMessage && (
            <p className={imprecise ? "geo geo--warn" : "geo"} role="status" aria-live="polite">
              {geoMessage}
            </p>
          )}
          {imprecise && <p className="geo geo--warn">{t.imprecise}</p>}
          {picking && <p className="muted">{t.pinHelp}</p>}
          {(fix || picking) && (
            <PinMap
              pin={fix}
              onPick={picking ? pick : undefined}
              fit={!picking}
              label={picking ? t.mapLabel : t.stepWhere}
            />
          )}
          <p className="facts">
            {!picking && (
              <button type="button" className="btn btn--secondary btn--small" onClick={() => { stopWatching(); setPicking(true); }}>
                {t.movePin}
              </button>
            )}
            {picking && geo !== "insecure" && geo !== "denied" && (
              <button type="button" className="btn btn--secondary btn--small" onClick={locate}>
                {t.useGps}
              </button>
            )}
          </p>
          <label className="field">
            <span className="field__label">{t.landmarkLabel}</span>
            <input
              className="field__input"
              type="text"
              maxLength={200}
              value={landmark}
              onChange={(e) => setLandmark(e.target.value)}
              placeholder={t.landmarkHint}
              autoComplete="off"
              enterKeyHint="send"
            />
          </label>
          <label className="check">
            <input type="checkbox" checked={victim} onChange={(e) => setVictim(e.target.checked)} />
            <span>{t.victimLabel}</span>
          </label>
        </fieldset>
      )}

      {error && (
        <p className="geo geo--danger" role="alert">
          {error}
        </p>
      )}

      {type && (
        <button type="submit" className="btn btn--danger btn--block" disabled={geo === "locating" && !fix}>
          {geo === "locating" && !fix ? t.locating : t.send}
        </button>
      )}
    </form>
  );
}
