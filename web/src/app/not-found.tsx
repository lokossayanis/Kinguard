import { EmptyState } from "@/components/ui";
import { fr } from "@/lib/i18n/fr";
import { en } from "@/lib/i18n/en";

// No request context here: show both languages rather than guess.
export default function NotFound() {
  return (
    <main className="page">
      <EmptyState title={fr.notFound.title}>
        <p>{fr.notFound.body}</p>
        <p lang="en">
          <strong>{en.notFound.title}.</strong> {en.notFound.body}
        </p>
      </EmptyState>
    </main>
  );
}
