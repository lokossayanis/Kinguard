/**
 * Types of the KinGuard API contract. Incident and shared-link types come with the
 * dispatch map and the pre-alert sheet (#66, #68): docs/api/incidents-api.md.
 */

/** The error envelope of every non-2xx answer: `{"error": {"code", "message"}}`. */
export interface ApiErrorBody {
  error?: { code?: string; message?: string };
}
