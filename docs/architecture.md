# Architecture and integration boundaries

## Runtime flow

1. FastAPI validates request shape, avatar consent flag, project reference, API key/JWT, rate limit, and basic text moderation.
2. Jobs are persisted in SQLAlchemy models and sent to Celery over Redis, or executed as in-process background work if Celery is disabled/unavailable.
3. The worker performs the mock scene-planning/render/QC stages. FFmpeg renders a valid MP4 title card with silent audio. Job state and artifact row are committed in PostgreSQL.
4. Artifacts remain on the shared Docker volume and are uploaded to the configured S3-compatible bucket. API streams from the shared path or falls back to object storage.
5. Terminal job events are delivered to allowlisted HTTPS webhooks; clients can poll or consume SSE.

## Extending providers

`backend/app/providers.py` defines the current mock video/TTS implementations. Implementations should expose async `render`/`synthesize` methods, read secrets only from `Settings`, raise `ProviderError` for provider failures, and be selected in `get_video_provider`/`get_tts_provider`. Keep remote asset fetching behind a trusted storage adapter; do not download arbitrary user URLs in request handlers.

The registry exposes extensible video kinds, languages/dialects, templates, and voices. The configured provider environment variables are secret injection points only and do not imply that vendor-specific adapters ship in this starter.

## Current supported behavior

| Area | Local behavior |
|---|---|
| Video generation | Mock MP4 title-card render, aspect ratio/duration, job lifecycle |
| Editing | FFmpeg merge, grayscale, denoise, subtitle overlay; optional audio normalization |
| TTS/STT/translation | Explicit mock responses; no speech synthesis, recognition, or language translation |
| Auth | Optional API key, API-key-to-JWT token endpoint; unset API key is development-only open access |
| Storage | Shared local volume and S3-compatible artifact upload/download fallback |
| Safety | Basic prompt blocks, avatar-consent flag, upload limits, webhook HTTPS host allowlist |

The mock registry lists product categories and languages as extensible options, not as claims of production model coverage. Provider-specific moderation, consent proof, copyright provenance, and translation quality need implementation before production.
