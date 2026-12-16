from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, model_validator


VideoKind = Literal[
    "text-to-video", "image-to-video", "avatar-presenter", "explainer", "slideshow",
    "ad", "reel", "educational", "documentary", "animation", "subtitles-dubbing",
    "music-video", "podcast-clip", "social-template", "screen-enhancement",
    "auto-caption", "video-translation", "repurpose",
]


class GenerateRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=4000)
    kind: VideoKind = "text-to-video"
    language: str = "en"
    dialect: str | None = None
    voice_id: str | None = None
    duration_seconds: int = Field(default=5, ge=2, le=60)
    aspect_ratio: Literal["16:9", "9:16", "1:1"] = "16:9"
    template_id: str | None = None
    project_id: str | None = None
    source_url: HttpUrl | None = None
    image_url: HttpUrl | None = None
    script: str | None = Field(default=None, max_length=8000)
    avatar_consent: bool = False

    @model_validator(mode="after")
    def require_consent_for_avatar(self):
        if self.kind == "avatar-presenter" and not self.avatar_consent:
            raise ValueError("avatar_consent must be true for avatar generation")
        return self


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    locale: str = "ar"


class ImageRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=4000)
    aspect_ratio: Literal["16:9", "9:16", "1:1"] = "1:1"


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=2000)


class TTSRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    language: str = "en"
    dialect: str | None = None
    voice_id: str | None = None
    speed: float = Field(default=1.0, ge=0.5, le=2.0)
    pitch: float = Field(default=1.0, ge=0.5, le=2.0)


class TranslateRequest(BaseModel):
    text: str = Field(min_length=1, max_length=20000)
    target_language: str
    source_language: str | None = None
    format: Literal["text", "srt", "ass"] = "text"


class EditRequest(BaseModel):
    video_ids: list[str] = Field(min_length=1, max_length=20)
    operations: list[str] = Field(default_factory=list)
    subtitle_text: str | None = None
    music_url: HttpUrl | None = None
