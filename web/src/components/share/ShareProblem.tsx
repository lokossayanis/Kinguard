import { EmptyState } from "@/components/ui";
import type { Messages } from "@/lib/i18n";

type Problem = "expired" | "not_found" | "unavailable";

const KEY = { expired: "expired", not_found: "notFound", unavailable: "unavailable" } as const;

/** Every failure says what to do next. */
export function ShareProblem({ problem, t }: { problem: Problem; t: Messages }) {
  const { title, body } = t[KEY[problem]];
  return (
    <EmptyState title={title}>
      <p>{body}</p>
    </EmptyState>
  );
}
