import type { SharedCase } from "@/lib/api/types";
import { adviceFor } from "@/lib/case/advice";
import { formatDateTime } from "@/lib/case/format";
import type { Lang, Messages } from "@/lib/i18n";
import { AdviceList } from "./AdviceList";
import { CaseHeadline } from "./CaseHeadline";
import { StageBar } from "./StageBar";
import { Timeline } from "./Timeline";

/** The whole case, in reading order for someone who just got the alert: what, what to do, why. */
export function CaseView({ share, lang, t }: { share: SharedCase; lang: Lang; t: Messages }) {
  const { case: detail, time_zone: zone } = share;
  return (
    <>
      <CaseHeadline detail={detail} lang={lang} t={t} />
      <AdviceList advice={adviceFor(detail, t)} t={t} />
      <StageBar stage={detail.stage} t={t} />
      <Timeline items={detail.timeline} lang={lang} zone={zone} t={t} />
      <footer className="section muted">
        <p>{t.privacy}</p>
        <p>{t.expiresAt(formatDateTime(share.expires_at, lang, zone))}</p>
      </footer>
    </>
  );
}
