import { Badge, Callout } from "@/components/ui";
import type { CaseDetail } from "@/lib/api/types";
import { daySpan, listOf } from "@/lib/case/format";
import { labelOf, type Lang, type Messages } from "@/lib/i18n";

const TONE = { alert_trusted: "danger", warn_user: "warn", watch: "info", none: "info" } as const;

export function CaseHeadline({ detail, lang, t }: { detail: CaseDetail; lang: Lang; t: Messages }) {
  const tone = labelOf(TONE, detail.level, "warn") as "danger" | "warn" | "info";
  const channels = listOf(
    detail.channels.map((c) => labelOf(t.channel, c, t.unknown)),
    lang,
  );
  const days = daySpan(detail.opened_at, detail.updated_at);
  return (
    <Callout tone={tone} heading="h1" role={tone === "danger" ? "alert" : undefined}
      title={labelOf(t.headline, detail.level, t.headline.warn_user)}>
      <p>
        {t.intro(detail.items, channels, days)}
        {tone !== "info" && ` ${t.scamPath}`}
      </p>
      <p className="facts">
        <Badge tone={tone === "info" ? "primary" : tone}>{t.riskLabel(detail.risk)}</Badge>
        {detail.fast_path && <Badge tone="danger">{t.fastPath}</Badge>}
      </p>
    </Callout>
  );
}
