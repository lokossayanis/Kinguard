"use client";

import { useActionState } from "react";
import type { PairState } from "@/app/dispatch/actions";
import type { Lang } from "@/lib/i18n";
import type { DispatchMessages } from "@/lib/i18n/messages";

type PairFn = (prev: PairState, form: FormData) => Promise<PairState>;

/** The pairing form of a console; `pair` is the Server Function of that console. */
export function PairForm({ lang, t, pair }: { lang: Lang; t: DispatchMessages; pair: PairFn }) {
  const [state, action, pending] = useActionState<PairState, FormData>(pair, { error: null });
  const error =
    state.error === "bad_code" ? t.badCode : state.error === "rate_limited" ? t.rateLimited : state.error ? t.unavailable : null;
  return (
    <form action={action} className="stack">
      <input type="hidden" name="lang" value={lang} />
      <label className="field">
        <span className="field__label">{t.codeLabel}</span>
        <input
          className="field__input field__input--code"
          name="code"
          inputMode="numeric"
          autoComplete="one-time-code"
          pattern="[0-9]{6}"
          maxLength={6}
          required
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? "pair-error" : undefined}
        />
      </label>
      {error && (
        <p id="pair-error" className="geo geo--danger" role="alert">
          {error}
        </p>
      )}
      <button type="submit" className="btn btn--primary" disabled={pending}>
        {t.pair}
      </button>
    </form>
  );
}
