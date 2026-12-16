import asyncio
import hashlib
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from celery import Celery

from app.config import settings
from app.database import SessionLocal
from app.models import Job, Video, Webhook
from app.providers import edit_video_files, get_video_provider, moderate_text
from app.storage import store_artifact

logger = logging.getLogger(__name__)
celery_app = Celery("ai_video_studio", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.update(task_serializer="json", accept_content=["json"], result_serializer="json",
                       task_track_started=True, broker_connection_retry_on_startup=True)


def run_generation(job_id: str) -> None:
    db = SessionLocal()
    job = db.get(Job, job_id)
    if job is None:
        db.close()
        logger.error("Generation job %s does not exist", job_id)
        return
    try:
        payload = json.loads(job.request_json)
        if payload.get("action") == "edit":
            _run_edit(db, job, payload)
            return
        job.status, job.stage, job.progress = "running", "moderation", 0.1
        job.updated_at = datetime.now(timezone.utc)
        db.commit()
        text = payload.get("script") or payload["prompt"]
        moderate_text(text)
        job.stage, job.progress = "scene-planning", 0.25
        db.commit()
        cache_key = hashlib.sha256(
            (settings.generation_provider + "\0" +
             json.dumps(payload, sort_keys=True, ensure_ascii=False)).encode("utf-8")
        ).hexdigest()
        cached_video = db.query(Video).filter(Video.cache_key == cache_key).first()
        if cached_video:
            job.status, job.stage, job.progress, job.video_id = "completed", "published", 1.0, cached_video.id
            job.updated_at = datetime.now(timezone.utc)
            db.commit()
            _notify_webhooks(db, job, "job.completed")
            return
        video_id = str(uuid4())
        output = Path(settings.video_output_dir) / f"{video_id}.mp4"
        job.stage, job.progress = "rendering", 0.45
        db.commit()
        asyncio.run(get_video_provider().render(text, payload["duration_seconds"],
                                                payload["aspect_ratio"], output))
        job.stage, job.progress = "quality-control", 0.9
        db.commit()
        if not output.is_file() or output.stat().st_size < 500:
            raise RuntimeError("Rendered video failed quality-control validation")
        storage_key = store_artifact(output, f"videos/{video_id}.mp4")
        video = Video(id=video_id, project_id=payload.get("project_id"), job_id=job_id,
                      title=text[:200], path=str(output), storage_key=storage_key, cache_key=cache_key,
                      duration_seconds=payload["duration_seconds"])
        db.add(video)
        job.status, job.stage, job.progress, job.video_id = "completed", "published", 1.0, video_id
        job.updated_at = datetime.now(timezone.utc)
        db.commit()
        _notify_webhooks(db, job, "job.completed")
    except Exception as exc:
        logger.exception("Generation job %s failed", job_id)
        db.rollback()
        job = db.get(Job, job_id)
        if job:
            job.status, job.stage, job.error = "failed", "failed", str(exc)[:1000]
            job.updated_at = datetime.now(timezone.utc)
            db.commit()
            _notify_webhooks(db, job, "job.failed")
        if isinstance(exc, OSError):
            raise
    finally:
        db.close()


def _run_edit(db, job: Job, payload: dict) -> None:
    job.status, job.stage, job.progress = "running", "editing", 0.2
    db.commit()
    videos = [db.get(Video, video_id) for video_id in payload["video_ids"]]
    if any(video is None or not Path(video.path).is_file() for video in videos):
        raise RuntimeError("One or more source video artifacts are unavailable")
    output_id = str(uuid4())
    output = Path(settings.video_output_dir) / f"{output_id}.mp4"
    asyncio.run(edit_video_files([Path(video.path) for video in videos], output,
                                 payload["operations"], payload.get("subtitle_text")))
    if not output.is_file() or output.stat().st_size < 500:
        raise RuntimeError("Edited video failed quality-control validation")
    storage_key = store_artifact(output, f"videos/{output_id}.mp4")
    video = Video(id=output_id, job_id=job.id, title="Edited video", path=str(output),
                  storage_key=storage_key, duration_seconds=max(item.duration_seconds for item in videos))
    db.add(video)
    job.status, job.stage, job.progress, job.video_id = "completed", "published", 1.0, output_id
    job.updated_at = datetime.now(timezone.utc)
    db.commit()
    _notify_webhooks(db, job, "job.completed")


def _notify_webhooks(db, job: Job, event: str) -> None:
    for webhook in db.query(Webhook).filter(Webhook.active.is_(True)).all():
        if event not in webhook.events.split(","):
            continue
        try:
            import httpx
            response = httpx.post(webhook.url, json={"event": event, "job_id": job.id, "status": job.status,
                                                     "video_id": job.video_id, "error": job.error}, timeout=5)
            response.raise_for_status()
        except httpx.HTTPError:
            logger.exception("Webhook delivery failed for %s", webhook.id)


@celery_app.task(name="app.tasks.generate_video", autoretry_for=(OSError,), retry_backoff=True,
                 retry_kwargs={"max_retries": 3})
def generate_video(job_id: str) -> None:
    run_generation(job_id)
