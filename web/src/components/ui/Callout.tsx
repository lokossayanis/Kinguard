import type { ReactNode } from "react";

type CalloutTone = "info" | "warn" | "danger";

interface CalloutProps {
  tone: CalloutTone;
  title: string;
  /** "alert" for something the reader must act on now; read once by screen readers. */
  role?: "alert" | "status";
  /** h1 when the callout is the page headline, h2 inside a page. */
  heading?: "h1" | "h2";
  children?: ReactNode;
}

export function Callout({ tone, title, role, heading: Heading = "h2", children }: CalloutProps) {
  return (
    <section className={`callout callout--${tone}`} role={role}>
      <Heading className="callout__title">{title}</Heading>
      {children}
    </section>
  );
}
