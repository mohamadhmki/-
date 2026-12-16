from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    app_secret_key: str = "local-development-secret-change-me"
    api_key: str = ""
    database_url: str = "sqlite:///./studio.db"
    redis_url: str = "redis://localhost:6379/0"
    storage_endpoint: str = ""
    storage_access_key: str = ""
    storage_secret_key: str = ""
    storage_bucket: str = "studio"
    storage_public_url: str = ""
    video_output_dir: str = "./data/videos"
    public_base_url: str = "http://localhost:8000"
    cors_origins: str = "*"
    webhook_allowed_hosts: str = ""
    generation_provider: str = "mock"
    tts_provider: str = "mock"
    runway_api_key: str = ""
    pika_api_key: str = ""
    luma_api_key: str = ""
    elevenlabs_api_key: str = ""
    azure_speech_key: str = ""
    google_application_credentials: str = ""
    hf_token: str = ""
    jwt_access_token_minutes: int = 60
    rate_limit_per_minute: int = 60
    max_upload_mb: int = 100
    enable_celery: bool = True
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
