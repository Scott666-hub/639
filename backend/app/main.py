"""FastAPI 应用入口（v1.0 感知与接入原型）。"""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .alert_engine import AlertEngine
from .config import Settings, settings as default_settings
from .database import Database
from .mqtt_gateway import MqttGateway
from .pipeline import TelemetryPipeline
from .routers import dashboard, devices, telemetry
from .timeseries import InfluxWriter

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or default_settings
    db = Database(cfg.db_path)
    influx = InfluxWriter(cfg)
    pipeline = TelemetryPipeline(db, AlertEngine(db, cfg), influx)
    gateway = MqttGateway(cfg, pipeline)

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        gateway.start()
        yield
        gateway.stop()
        db.close()

    application = FastAPI(
        title=cfg.app_name, version="1.0.0",
        description="Team 639 智慧物流监测调度系统 · 感知与接入原型",
        lifespan=lifespan,
    )
    application.state.settings = cfg
    application.state.db = db
    application.state.pipeline = pipeline
    application.state.gateway = gateway
    application.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
    application.include_router(dashboard.router)
    application.include_router(devices.router)
    application.include_router(telemetry.router)
    return application


app = create_app()
