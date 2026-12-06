import { useId } from "react";
import type { Advice } from "@/lib/case/advice";
import type { Messages } from "@/lib/i18n";

export function AdviceList({ advice, t }: { advice: Advice[]; t: Messages }) {
  const titleId = useId();
  const [paidTitle, paidDetail] = t.adviceIfPaid;
  return (
    <section className="card section" aria-labelledby={titleId}>
      <h2 id={titleId} className="section__title">{t.adviceTitle}</h2>
      <ol className="advice">
        {advice.map(([title, detail]) => (
          <li key={title} className="advice__item">
            <strong>{title}</strong> {detail}
          </li>
        ))}
      </ol>
      <p className="muted">
        <strong>{paidTitle}</strong> {paidDetail}
      </p>
    </section>
  );
}
