import { useId } from "react";
import { STAGES } from "@/lib/api/types";
import type { Messages } from "@/lib/i18n";

/**
 * The five stages of a scam, the current one marked. Color is never the only cue:
 * each step has its name, and the current one is announced as the current step.
 */
export function StageBar({ stage, t }: { stage: string; t: Messages }) {
  const titleId = useId();
  const current = STAGES.findIndex((s) => s === stage);
  return (
    <section className="section" aria-labelledby={titleId}>
      <h2 id={titleId} className="section__title">{t.stagesTitle}</h2>
      <ol className="stages">
        {STAGES.map((s, i) => {
          const state = i < current ? "done" : i === current ? "current" : "todo";
          return (
            <li key={s} className={`stages__step stages__step--${state}`}
              aria-current={state === "current" ? "step" : undefined}>
              <span className="stages__bar" aria-hidden="true" />
              <span>{t.stage[s]}</span>
              {state === "current" && <span className="visually-hidden">({t.stageNow})</span>}
            </li>
          );
        })}
      </ol>
    </section>
  );
}
