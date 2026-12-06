import { Badge, Callout, Card, EmptyState, LinkButton, type Tone } from "@/components/ui";

/**
 * Visual contract of the web app: every primitive in every state on one screen.
 * Check it by eye after touching tokens.css or components/ui.
 */
const TONES: Tone[] = ["neutral", "primary", "warn", "danger"];

export default function DesignSystem() {
  return (
    <main className="page" lang="en">
      <h1>Design system</h1>
      <Card>
        <h2 className="section__title">Badges</h2>
        <p className="facts">{TONES.map((tone) => <Badge key={tone} tone={tone}>{tone}</Badge>)}</p>
      </Card>
      <Callout tone="info" title="Callout info"><p>Body text.</p></Callout>
      <Callout tone="warn" title="Callout warn"><p>Body text.</p></Callout>
      <Callout tone="danger" title="Callout danger"><p>Body text.</p></Callout>
      <Card>
        <h2 className="section__title">Link buttons</h2>
        <p className="facts">
          <LinkButton href="#">Primary</LinkButton>
          <LinkButton href="#" variant="secondary">Secondary</LinkButton>
          <LinkButton href="#" variant="secondary" small aria-current="true">Current</LinkButton>
        </p>
      </Card>
      <EmptyState title="Empty state"><p>What to do next.</p></EmptyState>
    </main>
  );
}
