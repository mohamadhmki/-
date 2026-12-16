import os
import shutil

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["VIDEO_OUTPUT_DIR"] = "/tmp/ai-video-studio-test"
os.environ["ENABLE_CELERY"] = "false"

from fastapi.testclient import TestClient

from app.main import app
from app.providers import ModerationError, moderate_text
from app.schemas import GenerateRequest


def test_health_and_registries():
    with TestClient(app) as client:
        assert client.get("/health").json()["status"] == "ok"
        assert "ar" in [item["code"] for item in client.get("/v1/languages").json()["items"]]
        assert "text-to-video" in client.get("/v1/video-kinds").json()["items"]


def test_avatar_requires_consent():
    try:
        GenerateRequest(prompt="Presenter", kind="avatar-presenter")
    except ValueError as exc:
        assert "avatar_consent" in str(exc)
    else:
        raise AssertionError("Avatar without explicit consent must be rejected")


def test_moderation_blocks_nonconsensual_impersonation():
    try:
        moderate_text("Please make a deepfake of this person")
    except ModerationError:
        pass
    else:
        raise AssertionError("Moderation should reject non-consensual deepfake requests")


def test_project_and_mock_job_lifecycle():
    with TestClient(app) as client:
        project = client.post("/v1/projects", json={"name": "Smoke project"})
        assert project.status_code == 201
        request_payload = {
            "prompt": "A calm ocean at sunrise", "duration_seconds": 2,
            "project_id": project.json()["id"],
        }
        response = client.post("/v1/videos/generate", json=request_payload)
        assert response.status_code == 202
        job = client.get(f"/v1/jobs/{response.json()['job_id']}").json()
        if shutil.which("ffmpeg"):
            assert job["status"] == "completed", job
            video = client.get(f"/v1/videos/{job['video_id']}")
            assert video.status_code == 200
            assert video.content[4:8] == b"ftyp"
            cached = client.post("/v1/videos/generate", json=request_payload)
            cached_job = client.get(f"/v1/jobs/{cached.json()['job_id']}").json()
            assert cached_job["status"] == "completed"
            assert cached_job["video_id"] == job["video_id"]
        else:
            assert job["status"] == "failed"
            assert "FFmpeg is required" in job["error"]


def test_mock_speech_endpoints_are_explicit():
    with TestClient(app) as client:
        speech = client.post("/v1/tts", json={"text": "test speech"})
        assert speech.status_code == 200
        assert speech.content.startswith(b"RIFF")
        transcript = client.post("/v1/transcribe", files={
            "file": ("sample.wav", speech.content, "audio/wav"),
        })
        assert transcript.status_code == 200
        assert transcript.json()["provider"] == "mock"
        translated = client.post("/v1/translate", json={
            "text": "hello", "target_language": "ar",
        })
        assert translated.json()["text"] == "hello"
        assert "Mock translation" in translated.json()["warning"]


def test_local_chat_and_image_generation():
    with TestClient(app) as client:
        chat = client.post("/v1/chat", json={"message": "أنشئ صورة لغروب الشمس", "locale": "ar"})
        assert chat.status_code == 200
        assert chat.json()["intent"] == "image"
        assert chat.json()["external_api"] is False
        image = client.post("/v1/images/generate", json={
            "prompt": "A calm sunset over the ocean",
            "aspect_ratio": "1:1",
        })
        assert image.status_code == 200
        assert image.headers["content-type"] == "image/png"
        assert image.content.startswith(b"\x89PNG")
