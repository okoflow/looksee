from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import find_dotenv
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from shared import ModelId

COCO_MODEL_ID = "dfine-s-coco"
COCO_MODEL_URL = "https://github.com/okoflow/looksee/releases/download/model-dfine-s-coco-v1/dfine-s-coco.tar.gz"
COCO_MODEL_SHA256 = "dd55398761eb38a7d7a476d386cc7c97494bd85ca53ac51962a73bd4e5ffd07c"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=find_dotenv(),
        extra="ignore",
    )

    app_name: str = "Looksee API"

    license_key: str | None = None

    database_url: str = "postgresql+asyncpg://looksee:looksee@localhost:5432/looksee"
    redis_url: str = "redis://localhost:6379/0"

    consumer_group: str = "api-workers"

    mediamtx_api_url: str = "http://localhost:9997"
    mtx_media_user: str = "media"
    mtx_media_password: str = ""

    s3_endpoint_url: str = ""
    s3_access_key_id: str = ""
    s3_secret_access_key: str = ""
    s3_bucket: str = ""
    s3_region: str = "auto"
    s3_prefix: str = ""
    media_cache_dir: str = "./data/media-cache"
    media_mount_dir: str = "/media"

    models_dir: Path = Path("./models")
    # Bundle installed into an empty models directory on first start; an empty URL skips it.
    default_model_id: ModelId = COCO_MODEL_ID
    default_model_url: str = COCO_MODEL_URL
    default_model_sha256: str | None = Field(default=None, pattern=r"^([0-9a-fA-F]{64})?$")
    # models-init gives the models directory to this uid:gid so the API can install and remove.
    models_owner_uid: int | None = Field(default=None, ge=0)
    models_owner_gid: int | None = Field(default=None, ge=0)
    # Looksee model service that serves licensed models; empty lists only the free ones.
    model_hub_url: str = ""
    event_cooldown_seconds: float = Field(default=2.0, ge=0.0, allow_inf_nan=False)
    event_timezone: ZoneInfo = ZoneInfo("UTC")

    reconcile_interval_seconds: float = Field(default=30.0, gt=0.0, allow_inf_nan=False)

    snapshots_dir: Path = Path("./data/snapshots")

    # AI check nodes: model calls run beside the frame path, at most this many at once.
    ai_check_concurrency: int = Field(default=2, ge=1, le=32)
    ai_check_queue_size: int = Field(default=32, ge=1, le=1024)
    ai_check_timeout_seconds: float = Field(default=30.0, gt=0.0, le=600.0, allow_inf_nan=False)

    retention_interval_seconds: float = Field(default=3600.0, gt=0.0, allow_inf_nan=False)

    secret_key: str | None = None
    secret_key_file: Path = Path("./data/secret.key")
    auth_cookie_secure: bool = False

    cors_origin_regex: str = r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"

    @field_validator(
        "license_key",
        "secret_key",
        mode="before",
    )
    @classmethod
    def blank_optional_to_none(cls, value: object) -> object:
        """Treat blank env values as unset so integrations key off `is None` only."""
        if isinstance(value, str) and not value.strip():
            return None

        return value


settings = Settings()
