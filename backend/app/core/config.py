"""AutoHotel ???? ?? ?? PostgreSQL + pgvector"""
import os
from pathlib import Path
from pydantic_settings import BaseSettings

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    APP_NAME: str = "AutoHotel ????????"
    VERSION: str = "1.0.0"
    DEBUG: bool = True
    CORS_ORIGINS: str = "*"

    # ??? ?? ?? PostgreSQL????? SQLite
    DATABASE_URL: str = "postgresql+asyncpg://autohotel:autohotel_secret@localhost:5432/autohotel"
    DATABASE_IS_SQLITE: bool = False

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # pgvector ??
    VECTOR_DIM: int = 576
    VECTOR_INDEX_TYPE: str = "ivfflat"

    # JWT
    SECRET_KEY: str = "autohotel-dev-secret-change-in-production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480

    # ??
    RTSP_USERNAME: str = "admin"
    RTSP_PASSWORD: str = "admin123"
    CAMERA_COUNT: int = 9

    # ????
    FACE_SIMILARITY_THRESHOLD: float = 0.65
    FACE_DETECTION_INTERVAL: float = 2.0

    # ??
    CURFEW_START_HOUR: int = 0
    CURFEW_END_HOUR: int = 6

    # ??
    LOCK_TYPE: str = "smart"
    LOCK_MQTT_BROKER: str = "localhost"
    LOCK_MQTT_PORT: int = 1883

    # OTA ??
    MEITUAN_API_URL: str = ""
    MEITUAN_API_KEY: str = ""
    MEITUAN_API_SECRET: str = ""
    FLIGGY_API_URL: str = ""
    FLIGGY_API_KEY: str = ""
    FLIGGY_API_SECRET: str = ""
    CTRIP_API_URL: str = ""
    CTRIP_API_KEY: str = ""
    CTRIP_API_SECRET: str = ""

    # ??
    WECHAT_WEBHOOK_URL: str = ""
    FEISHU_WEBHOOK_URL: str = ""

    # ?????? (PSB)
    PSB_ENABLED: bool = False
    PSB_API_URL: str = ""


settings = Settings()
