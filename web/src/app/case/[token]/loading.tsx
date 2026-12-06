/** Shown while the server fetches the case; plain text so it works before any CSS. */
export default function Loading() {
  return (
    <main className="page" aria-busy="true">
      <p className="muted" role="status">KinGuard…</p>
    </main>
  );
}
