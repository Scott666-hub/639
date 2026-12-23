"""应用配置：全部通过环境变量注入，禁止将密钥写入仓库。"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except ValueError:
        return default


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def _env_bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class Settings:
    """系统运行时配置。"""

    app_name: str = "Team 639 智慧物流监测调度系统"
    app_version: str = "3.0.0"

    db_path: str = field(default_factory=lambda: os.getenv("DB_PATH", str(PROJECT_ROOT / "data" / "logistics.db")))
    telemetry_retention_days: int = field(default_factory=lambda: _env_int("TELEMETRY_RETENTION_DAYS", 90))

    # MQTT 接入：未配置外部 Broker 时启用进程内内存总线，方便本地零依赖演示
    mqtt_enabled: bool = field(default_factory=lambda: _env_bool("MQTT_ENABLED", False))
    mqtt_broker_host: str = field(default_factory=lambda: os.getenv("MQTT_BROKER_HOST", "127.0.0.1"))
    mqtt_broker_port: int = field(default_factory=lambda: _env_int("MQTT_BROKER_PORT", 1883))
    mqtt_username: str = field(default_factory=lambda: os.getenv("MQTT_USERNAME", ""))
    mqtt_password: str = field(default_factory=lambda: os.getenv("MQTT_PASSWORD", ""))
    mqtt_topic_prefix: str = field(default_factory=lambda: os.getenv("MQTT_TOPIC_PREFIX", "639/v1"))

    # 可选时序数据库（InfluxDB 2.x）；留空则仅使用本地 SQLite 时序表
    influxdb_url: str = field(default_factory=lambda: os.getenv("INFLUXDB_URL", ""))
    influxdb_token: str = field(default_factory=lambda: os.getenv("INFLUXDB_TOKEN", ""))
    influxdb_org: str = field(default_factory=lambda: os.getenv("INFLUXDB_ORG", "team639"))
    influxdb_bucket: str = field(default_factory=lambda: os.getenv("INFLUXDB_BUCKET", "logistics"))

    # 默认预警阈值
    temp_min: float = field(default_factory=lambda: _env_float("ALERT_TEMP_MIN", -10.0))
    temp_max: float = field(default_factory=lambda: _env_float("ALERT_TEMP_MAX", 45.0))
    humidity_min: float = field(default_factory=lambda: _env_float("ALERT_HUMIDITY_MIN", 10.0))
    humidity_max: float = field(default_factory=lambda: _env_float("ALERT_HUMIDITY_MAX", 90.0))
    vibration_max: float = field(default_factory=lambda: _env_float("ALERT_VIBRATION_MAX", 3.0))
    battery_min: float = field(default_factory=lambda: _env_float("ALERT_BATTERY_MIN", 15.0))
    offline_seconds: int = field(default_factory=lambda: _env_int("ALERT_OFFLINE_SECONDS", 300))
    alert_cooldown_seconds: int = field(default_factory=lambda: _env_int("ALERT_COOLDOWN_SECONDS", 180))

    # 登录认证：前端默认启用登录门禁；AUTH_REQUIRED=true 时强制所有业务 API 也携带 Bearer 令牌
    auth_required: bool = field(default_factory=lambda: _env_bool("AUTH_REQUIRED", False))
    auth_token_hours: int = field(default_factory=lambda: _env_int("AUTH_TOKEN_HOURS", 12))

    cors_origins: str = field(default_factory=lambda: os.getenv("CORS_ORIGINS", "*"))


settings = Settings()
