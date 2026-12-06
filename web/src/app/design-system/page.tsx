import { StageBar } from "@/components/case/StageBar";
import { Timeline } from "@/components/case/Timeline";
import { Badge, Callout, Card, EmptyState, LinkButton, type Tone } from "@/components/ui";
import { STAGES, type TimelineItem } from "@/lib/api/types";
import { en } from "@/lib/i18n/en";

/**
 * Visual contract of the case page: every primitive in every state on one screen.
 * Check it by eye after touching tokens.css or components/ui.
 */
const TONES: Tone[] = ["neutral", "primary", "warn", "danger"];

const SAMPLE: TimelineItem[] = [
  { item_id: "a", channel: "sms", at: "2026-12-08T09:00:00Z", stage: "contact", signals: ["unrealistic_offer"], linked_by: ["new_case"] },
  { item_id: "b", channel: "whatsapp_notification", at: "2026-12-08T10:00:00Z", stage: "payment", signals: ["unlock_fee", "urgency"], linked_by: ["phone", "phone", "conversation"] },
  { item_id: "c", channel: "future_channel", at: "2026-12-08T11:00:00Z", stage: "future_stage", signals: ["future_signal"], linked_by: ["future_reason"] },
];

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
      {STAGES.map((stage) => <StageBar key={stage} stage={stage} t={en} />)}
      <Timeline items={SAMPLE} lang="en" zone="Africa/Porto-Novo" t={en} />
      <EmptyState title="Empty state"><p>What to do next.</p></EmptyState>
    </main>
  );
}
