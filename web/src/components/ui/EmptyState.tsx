import type { ReactNode } from "react";

export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <section className="empty card">
      <h1 className="empty__title">{title}</h1>
      {children}
    </section>
  );
}
