"""AutoHotel 核心配置"""
import os
from pathlib import Path
from pydantic_settings import BaseSettings

BASE_DIR = Path(__file__).resolve().parent.parent.parent

class Settings(BaseSettings):
    APP_NAME: str = "AutoHotel 智慧酒店管理系统"
    VERSION: str = "1.0.0"
    DEBUG: bool = True
    CORS_ORIGINS: str = "*"  # ???????????? "https://hotel.example.com"

    # 数据库
    DATABASE_URL: str = f"sqlite+aiosqlite:///{BASE_DIR / 'autohotel.db'}"

    # JWT
    SECRET_KEY: str = "autohotel-dev-secret-change-in-production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480

    # 监控
    RTSP_USERNAME: str = "admin"
    RTSP_PASSWORD: str = "admin123"
    CAMERA_COUNT: int = 9

    # 人脸识别
    FACE_SIMILARITY_THRESHOLD: float = 0.65
    FACE_DETECTION_INTERVAL: float = 2.0

    # 宵禁
    CURFEW_START_HOUR: int = 0
    CURFEW_END_HOUR: int = 6

    # 门锁
    LOCK_TYPE: str = "smart"  # smart / card
    LOCK_MQTT_BROKER: str = "localhost"
    LOCK_MQTT_PORT: int = 1883

    # OTA 平台
    MEITUAN_API_URL: str = ""
    MEITUAN_API_KEY: str = ""
    MEITUAN_API_SECRET: str = ""
    FLIGGY_API_URL: str = ""
    FLIGGY_API_KEY: str = ""
    FLIGGY_API_SECRET: str = ""
    CTRIP_API_URL: str = ""
    CTRIP_API_KEY: str = ""
    CTRIP_API_SECRET: str = ""

    # 通知
    WECHAT_WEBHOOK_URL: str = ""
    FEISHU_WEBHOOK_URL: str = ""

    # 公安旅业系统 (PSB)
    PSB_ENABLED: bool = False
    PSB_API_URL: str = ""


settings = Settings()
