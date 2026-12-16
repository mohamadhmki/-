# Security notes

- Store credentials in environment variables / GitHub Actions secrets only. Rotate the example Compose credentials before any shared deployment.
- Configure a strong `APP_SECRET_KEY` and non-empty `API_KEY` before exposing the service. The API intentionally permits unauthenticated local development when `API_KEY` is blank.
- Webhook registration requires HTTPS and an explicit `WEBHOOK_ALLOWED_HOSTS` hostname allowlist. Use controlled egress/DNS protections as well; the application-level check alone does not prevent DNS rebinding.
- Remote source, image, and music URLs are not fetched. This avoids turning the API into an SSRF proxy. Add user-owned upload/object-storage flows before enabling remote media ingest.
- Avatar generation requires `avatar_consent=true`; this is an assertion, not verified evidence. The included moderation list is minimal and must not be treated as a comprehensive abuse classifier.
- Set network-level upload limits, TLS termination, a restrictive CORS allowlist, persistent backups, and monitoring for deployment. Local Compose ports and credentials are for development.
