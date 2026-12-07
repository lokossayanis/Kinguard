"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { incidentAction } from "@/app/dispatch/actions";
import { LanguageSwitch } from "@/components/layout/LanguageSwitch";
import type { Action, Board, BoardResult } from "@/lib/api/dispatch";
import type { Incident } from "@/lib/api/types";
import { formatDuration, sortIncidents } from "@/lib/dispatch/logic";
import { fill, type Lang, type Messages } from "@/lib/i18n";
import { DispatchMap } from "./DispatchMap";
import { IncidentList } from "./IncidentList";
import { IncidentPanel } from "./IncidentPanel";

/** Poll period while the tab is visible. The API answers a city's board in milliseconds. */
const POLL_MS = 4000;
/** A new incident stays marked "New" this long. */
const NEW_FOR_MS = 60_000;

interface Props {
  lang: Lang;
  t: Messages;
  initial: Board;
  signOut: ReactNode;
}

export function DispatchConsole({ lang, t, initial, signOut }: Props) {
  const router = useRouter();
  const initialAt = initial.fetchedAt;
  const [board, setBoard] = useState<Board>(initial);
  const [fetchedAt, setFetchedAt] = useState(initialAt);
  const [offline, setOffline] = useState(false);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [now, setNow] = useState(initialAt);
  // Incidents seen for the first time after the page opened, with when.
  const [firstSeen, setFirstSeen] = useState<Record<string, number>>({});
  const known = useRef(new Set(initial.incidents.map((i) => i.id)));

  const accept = useCallback((next: Board) => {
    const at = Date.now();
    const fresh = next.incidents.filter((i) => !known.current.has(i.id));
    for (const i of fresh) known.current.add(i.id);
    if (fresh.length) setFirstSeen((seen) => ({ ...seen, ...Object.fromEntries(fresh.map((i) => [i.id, at])) }));
    setBoard(next);
    setFetchedAt(next.fetchedAt || at);
    setOffline(false);
  }, []);

  const refresh = useCallback(async () => {
    try {
      const response = await fetch("/dispatch/board", { cache: "no-store", credentials: "same-origin" });
      const result = (await response.json()) as BoardResult;
      if (result.kind === "ok") return accept(result.board);
      if (result.kind === "signed_out" || result.kind === "not_dispatcher") {
        // The server page explains what to do next.
        router.refresh();
        return;
      }
      setOffline(true);
    } catch {
      setOffline(true);
    }
  }, [accept, router]);

  // Poll while visible; refresh at once when the dispatcher comes back to the tab.
  useEffect(() => {
    let timer: number | null = null;
    const start = () => {
      if (timer === null) timer = window.setInterval(() => void refresh(), POLL_MS);
    };
    const stop = () => {
      if (timer !== null) window.clearInterval(timer);
      timer = null;
    };
    const onVisibility = () => {
      if (document.hidden) stop();
      else {
        void refresh();
        start();
      }
    };
    if (!document.hidden) start();
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      stop();
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [refresh]);

  // Timers tick every second.
  useEffect(() => {
    const tick = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(tick);
  }, []);

  const incidents = useMemo(() => sortIncidents(board.incidents), [board.incidents]);
  const selected = incidents.find((i) => i.id === selectedId) ?? null;
  const isNew = useCallback((id: string) => now - (firstSeen[id] ?? -Infinity) < NEW_FOR_MS, [firstSeen, now]);

  async function run(incident: Incident, action: Action) {
    setBusy(true);
    setNotice(null);
    const result = await incidentAction(incident.id, action);
    setBusy(false);
    if (result.kind === "ok") {
      setBoard((b) => ({ ...b, incidents: b.incidents.map((i) => (i.id === result.incident.id ? result.incident : i)) }));
      // Units change availability with an assignment or a closure: fetch them now.
      void refresh();
      return;
    }
    if (result.kind === "conflict") setNotice(t.dispatch.conflict);
    else if (result.kind === "unavailable") setNotice(t.dispatch.unavailable);
    await refresh();
  }

  const age = formatDuration(Math.max(0, (now - fetchedAt) / 1000));
  const typeLabel = useCallback((i: Incident) => t.incidentTypes[i.type] ?? i.type, [t]);

  return (
    <main className="dispatch" lang={lang}>
      <header className="dispatch__bar">
        <span className="brand">{t.brand}</span>
        <h1 className="dispatch__title">{t.dispatch.title}</h1>
        <p className="dispatch__count">{fill(t.dispatch.openIncidents, { n: board.incidents.length })}</p>
        <p className={offline ? "dispatch__sync dispatch__sync--stale" : "dispatch__sync"} role="status">
          {offline ? `${t.dispatch.unavailable} ${fill(t.dispatch.stale, { age })}` : fill(t.dispatch.updated, { age })}
        </p>
        <div className="dispatch__tools">
          <LanguageSwitch lang={lang} t={t} />
          {signOut}
        </div>
      </header>

      <div className="dispatch__body">
        <div className="dispatch__mapwrap">
          <DispatchMap
            incidents={incidents}
            units={board.units}
            selectedId={selectedId}
            onSelect={setSelectedId}
            label={t.dispatch.mapLabel}
            typeLabel={typeLabel}
          />
          <ul className="legend" aria-hidden="true">
            <li><span className="legend__dot legend__dot--reported" />{t.dispatch.legendReported}</li>
            <li><span className="legend__dot legend__dot--confirmed" />{t.dispatch.legendConfirmed}</li>
            <li><span className="legend__unit" />{t.dispatch.legendUnit}</li>
            <li><span className="legend__unit legend__unit--busy" />{t.dispatch.legendUnitBusy}</li>
          </ul>
        </div>

        <aside className="dispatch__side">
          {notice && (
            <p className="geo geo--warn" role="alert">
              {notice}
            </p>
          )}
          {selected ? (
            <IncidentPanel
              incident={selected}
              units={board.units}
              lang={lang}
              t={t}
              now={now}
              busy={busy}
              onAction={(action) => void run(selected, action)}
              onBack={() => setSelectedId(null)}
            />
          ) : (
            <IncidentList
              incidents={incidents}
              units={board.units}
              lang={lang}
              t={t}
              now={now}
              isNew={isNew}
              onSelect={setSelectedId}
            />
          )}
        </aside>
      </div>
    </main>
  );
}

