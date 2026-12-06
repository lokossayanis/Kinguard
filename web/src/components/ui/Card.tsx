import type { ReactNode } from "react";

export function Card({ labelledBy, children }: { labelledBy?: string; children: ReactNode }) {
  return (
    <section className="card section" aria-labelledby={labelledBy}>
      {children}
    </section>
  );
}
