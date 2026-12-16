/**
 * `GET /fleet/export?from=…&to=…`: the same incidents as the page, as a CSV file for the
 * insurer. Built here from the JSON report, so the API has one contract to keep.
 */
import { loadFleet } from "@/lib/api/fleet";
import { readSession } from "@/lib/dispatch/session";
import { parsePeriod, toCsv } from "@/lib/fleet/logic";

export const dynamic = "force-dynamic";

export async function GET(request: Request): Promise<Response> {
  const url = new URL(request.url);
  const period = parsePeriod(url.searchParams.get("from"), url.searchParams.get("to"), Date.now());
  const session = await readSession("fleet");
  const result = await loadFleet(session?.token ?? null, period.from, period.to);
  if (result.kind !== "ok") {
    const status = result.kind === "signed_out" ? 401 : result.kind === "not_buyer" ? 403 : 502;
    return new Response(result.kind, { status, headers: { "Content-Type": "text/plain; charset=utf-8" } });
  }
  // UTF-8 BOM: spreadsheet apps then read accents correctly.
  return new Response("﻿" + toCsv(result.report.incidents), {
    headers: {
      "Content-Type": "text/csv; charset=utf-8",
      "Content-Disposition": `attachment; filename="kinguard-incidents-${period.from}-${period.to}.csv"`,
      "Cache-Control": "private, no-store",
    },
  });
}
