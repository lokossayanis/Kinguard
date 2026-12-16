/** Shown while the API answers, so a slow 3G link never shows a blank page. */
export default function Loading() {
  return (
    <main className="page" aria-busy="true">
      <p className="muted">KinGuard…</p>
    </main>
  );
}
