import asyncio
import json
import logging
import os
import time
from contextlib import asynccontextmanager
from collections import defaultdict, deque
from pathlib import Path
from uuid import uuid4

from fastapi import BackgroundTasks, Depends, FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import authenticate, create_access_token
from app.config import settings
from app.database import Base, engine, get_db
from app.database import SessionLocal
from app.models import Job, Project, Video, Webhook
from app.providers import (LocalImageProvider, ModerationError, ProviderError,
                           get_tts_provider, moderate_text)
from app.registry import LANGUAGES, TEMPLATES, VIDEO_KINDS, VOICES
from app.schemas import (ChatRequest, EditRequest, GenerateRequest, ImageRequest,
                         ProjectCreate, TTSRequest, TranslateRequest)
from app.tasks import generate_video, run_generation

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("studio")
@asynccontextmanager
async def lifespan(_app: FastAPI):
    Path(settings.video_output_dir).mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="AI Video Studio API", version="1.0.0",
              description="Extensible video generation API. Local defaults use explicitly labeled mock providers.",
              lifespan=lifespan)
origins = [item.strip() for item in settings.cors_origins.split(",") if item.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins or ["*"], allow_credentials=False,
                   allow_methods=["*"], allow_headers=["*"])
_request_times: dict[str, deque[float]] = defaultdict(deque)


@app.middleware("http")
async def rate_limit(request: Request, call_next):
    if request.url.path in {"/health", "/docs", "/openapi.json"}:
        return await call_next(request)
    now = time.monotonic()
    bucket = _request_times[request.client.host if request.client else "unknown"]
    while bucket and now - bucket[0] > 60:
        bucket.popleft()
    if len(bucket) >= settings.rate_limit_per_minute:
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded"})
    bucket.append(now)
    return await call_next(request)


@app.get("/health")
def health():
    return {"status": "ok", "provider": settings.generation_provider}


@app.post("/v1/chat")
def studio_chat(body: ChatRequest, _user=Depends(authenticate)):
    try:
        moderate_text(body.message)
    except ModerationError as exc:
        raise HTTPException(400, str(exc)) from exc
    text = body.message.casefold()
    wants_image = any(word in text for word in ("image", "picture", "photo", "صورة", "رسمة", "صوره"))
    wants_video = any(word in text for word in ("video", "clip", "movie", "فيديو", "فلم", "مقطع"))
    if wants_image and not wants_video:
        intent = "image"
        reply = ("سأجهز لك هذه الصورة بالكامل داخل الخادم المحلي بدون خدمات خارجية."
                 if body.locale.startswith("ar") else
                 "I will create this image locally, without external API services.")
    elif wants_video:
        intent = "video"
        reply = ("سأحوّل الوصف إلى مقطع فيديو داخل الخادم المحلي."
                 if body.locale.startswith("ar") else
                 "I will turn this description into a local video.")
    else:
        intent = "prompt"
        reply = ("أنتج وصفاً إبداعياً وأضف نوعاً ومدة ونسبة عرض وإخراج محلي."
                 if body.locale.startswith("ar") else
                 "Describe the media type, duration, aspect ratio, and visual style you want.")
    return {
        "intent": intent,
        "prompt": body.message,
        "reply": reply,
        "provider": "local",
        "external_api": False,
    }


@app.post("/v1/images/generate")
async def generate_image(body: ImageRequest, _user=Depends(authenticate)):
    try:
        moderate_text(body.prompt)
        output = Path(settings.video_output_dir) / f"{uuid4()}.png"
        await LocalImageProvider().render(body.prompt, body.aspect_ratio, output)
    except (ModerationError, ProviderError) as exc:
        raise HTTPException(400 if isinstance(exc, ModerationError) else 503, str(exc)) from exc
    return FileResponse(output, media_type="image/png", filename="generated.png",
                        headers={"X-Generation-Provider": "local"})


@app.post("/v1/auth/token")
def token(authorization: str | None = Header(default=None)):
    if not settings.api_key:
        raise HTTPException(503, "Configure API_KEY before issuing JWT tokens")
    if authorization != f"Bearer {settings.api_key}":
        raise HTTPException(401, "Valid API key required")
    return {"access_token": create_access_token("api-user"), "token_type": "bearer"}


@app.post("/v1/videos/generate", status_code=202)
def create_generation(body: GenerateRequest, background: BackgroundTasks,
                      _user=Depends(authenticate), db: Session = Depends(get_db)):
    text = body.script or body.prompt
    try:
        moderate_text(text)
    except ModerationError as exc:
        raise HTTPException(400, str(exc)) from exc
    if body.project_id and db.get(Project, body.project_id) is None:
        raise HTTPException(404, "Project not found")
    job = Job(request_json=body.model_dump_json())
    db.add(job)
    db.commit()
    use_celery = settings.enable_celery and settings.redis_url and os.getenv("CELERY_WORKER", "") != "false"
    if use_celery:
        try:
            generate_video.delay(job.id)
        except Exception:
            logger.exception("Celery unavailable; running generation in API background")
            background.add_task(run_generation, job.id)
    else:
        background.add_task(run_generation, job.id)
    return {"job_id": job.id, "status": job.status, "events_url": f"/v1/jobs/{job.id}/events"}


@app.get("/v1/jobs/{job_id}")
def get_job(job_id: str, _user=Depends(authenticate), db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    return {"id": job.id, "status": job.status, "progress": job.progress, "stage": job.stage,
            "video_id": job.video_id, "error": job.error}


@app.get("/v1/jobs/{job_id}/events")
async def job_events(job_id: str, _user=Depends(authenticate), db: Session = Depends(get_db)):
    if db.get(Job, job_id) is None:
        raise HTTPException(404, "Job not found")

    async def events():
        last = None
        for _ in range(300):
            with SessionLocal() as session:
                job = session.get(Job, job_id)
                if job is None:
                    yield "event: error\ndata: {\"detail\":\"Job not found\"}\n\n"
                    return
                state = json.dumps({"status": job.status, "progress": job.progress,
                                    "stage": job.stage, "video_id": job.video_id})
                status = job.status
            if state != last:
                yield f"event: progress\ndata: {state}\n\n"
                last = state
            if status in {"completed", "failed"}:
                return
            await asyncio.sleep(1)
        yield "event: timeout\ndata: {}\n\n"
    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.get("/v1/videos/{video_id}")
def get_video(video_id: str, _user=Depends(authenticate), db: Session = Depends(get_db)):
    video = db.get(Video, video_id)
    if not video:
        raise HTTPException(404, "Video not found")
    path = Path(video.path)
    if path.is_file():
        return FileResponse(path, media_type=video.mime_type, filename=f"{video.id}.mp4")
    if video.storage_key and settings.storage_endpoint:
        import boto3
        from botocore.exceptions import BotoCoreError, ClientError
        client = boto3.client("s3", endpoint_url=settings.storage_endpoint,
                              aws_access_key_id=settings.storage_access_key,
                              aws_secret_access_key=settings.storage_secret_key,
                              region_name="us-east-1")
        try:
            body = client.get_object(Bucket=settings.storage_bucket, Key=video.storage_key)["Body"]
        except (BotoCoreError, ClientError) as exc:
            logger.exception("Could not retrieve video artifact %s", video_id)
            raise HTTPException(502, "Video storage is temporarily unavailable") from exc

        def stream():
            try:
                yield from body.iter_chunks(chunk_size=64 * 1024)
            finally:
                body.close()
        return StreamingResponse(stream(), media_type=video.mime_type,
                                 headers={"Content-Disposition": f'attachment; filename="{video.id}.mp4"'})
    raise HTTPException(410, "Video artifact is no longer available")


@app.post("/v1/tts")
async def synthesize(body: TTSRequest, _user=Depends(authenticate)):
    try:
        moderate_text(body.text)
        output = Path(settings.video_output_dir) / f"{uuid4()}.wav"
        await get_tts_provider().synthesize(body.text, output)
    except (ModerationError, ProviderError) as exc:
        raise HTTPException(400 if isinstance(exc, ModerationError) else 503, str(exc)) from exc
    return FileResponse(output, media_type="audio/wav", filename="speech.wav",
                        headers={"X-Voice-Provider": "mock"})


@app.post("/v1/transcribe")
async def transcribe(file: UploadFile = File(...), _user=Depends(authenticate)):
    if file.content_type not in {"audio/wav", "audio/mpeg", "audio/mp4", "video/mp4", "audio/webm"}:
        raise HTTPException(415, "Unsupported audio/video content type")
    data = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, "Upload exceeds configured size limit")
    await file.close()
    return {"text": "", "segments": [], "language": None, "provider": "mock",
            "warning": "Mock STT does not decode speech; install and configure faster-whisper for real transcripts.",
            "bytes_received": len(data)}


@app.post("/v1/translate")
def translate(body: TranslateRequest, _user=Depends(authenticate)):
    try:
        moderate_text(body.text)
    except ModerationError as exc:
        raise HTTPException(400, str(exc)) from exc
    if body.format != "text":
        return {"text": body.text, "format": body.format, "target_language": body.target_language,
                "provider": "mock", "warning": "Mock translation preserves input; configure a translation adapter."}
    return {"text": body.text, "source_language": body.source_language, "target_language": body.target_language,
            "provider": "mock", "warning": "Mock translation preserves input; configure a translation adapter."}


@app.post("/v1/edit", status_code=202)
def edit_video(body: EditRequest, background: BackgroundTasks, _user=Depends(authenticate),
               db: Session = Depends(get_db)):
    videos = [db.get(Video, video_id) for video_id in body.video_ids]
    if any(video is None for video in videos):
        raise HTTPException(404, "One or more videos were not found")
    if body.music_url:
        raise HTTPException(400, "Remote music URLs are not accepted; upload assets through a trusted storage adapter")
    job = Job(request_json=json.dumps({"action": "edit", **body.model_dump(mode="json")}))
    db.add(job)
    db.commit()
    use_celery = settings.enable_celery and bool(settings.redis_url)
    if use_celery:
        try:
            generate_video.delay(job.id)
        except Exception:
            logger.exception("Celery unavailable; running edit in API background")
            background.add_task(run_generation, job.id)
    else:
        background.add_task(run_generation, job.id)
    return {"job_id": job.id, "status": job.status, "events_url": f"/v1/jobs/{job.id}/events"}


@app.get("/v1/voices")
def voices(_user=Depends(authenticate)):
    return {"items": VOICES}


@app.get("/v1/languages")
def languages(_user=Depends(authenticate)):
    return {"items": LANGUAGES}


@app.get("/v1/video-kinds")
def video_kinds(_user=Depends(authenticate)):
    return {"items": VIDEO_KINDS}


@app.get("/v1/templates")
def templates(_user=Depends(authenticate)):
    return {"items": TEMPLATES}


@app.post("/v1/projects", status_code=201)
def create_project(body: ProjectCreate, _user=Depends(authenticate), db: Session = Depends(get_db)):
    project = Project(name=body.name, description=body.description)
    db.add(project)
    db.commit()
    db.refresh(project)
    return {"id": project.id, "name": project.name, "description": project.description}


@app.get("/v1/projects")
def list_projects(_user=Depends(authenticate), db: Session = Depends(get_db)):
    return {"items": [{"id": item.id, "name": item.name, "description": item.description}
                      for item in db.scalars(select(Project).order_by(Project.created_at.desc())).all()]}


@app.post("/v1/webhooks", status_code=201)
def create_webhook(url: str, events: str = "job.completed,job.failed",
                   _user=Depends(authenticate), db: Session = Depends(get_db)):
    from urllib.parse import urlparse
    parsed = urlparse(url)
    allowed = {host.strip() for host in settings.webhook_allowed_hosts.split(",") if host.strip()}
    if parsed.scheme != "https" or not allowed or parsed.hostname not in allowed:
        raise HTTPException(400, "Webhook URL must use HTTPS and WEBHOOK_ALLOWED_HOSTS must allow its host")
    webhook = Webhook(url=url, events=events)
    db.add(webhook)
    db.commit()
    db.refresh(webhook)
    return {"id": webhook.id, "url": webhook.url, "events": webhook.events}


@app.get("/v1/webhooks")
def list_webhooks(_user=Depends(authenticate), db: Session = Depends(get_db)):
    return {"items": [{"id": item.id, "url": item.url, "events": item.events}
                      for item in db.scalars(select(Webhook)).all()]}
