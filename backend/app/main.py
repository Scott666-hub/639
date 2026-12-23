"""FastAPI 应用入口：REST API + MQTT 网关 + 静态监控大屏。"""

from __future__ import annotations

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .alert_engine import AlertEngine
from .config import PROJECT_ROOT, Settings, settings as default_settings
from .database import Database
from .mqtt_gateway import MqttGateway
from .pipeline import TelemetryPipeline
from .routers import alerts, auth, dashboard, devices, shipments, telemetry
from .routers.auth import extract_token
from .timeseries import InfluxWriter

logger = logging.getLogger(__name__)
WEB_DIR = PROJECT_ROOT / "web"


def create_app(settings: Settings | None = None, seed_demo: bool = False) -> FastAPI:
    cfg = settings or default_settings
    db = Database(cfg.db_path)
    influx = InfluxWriter(cfg)
    alert_engine = AlertEngine(db, cfg)
    pipeline = TelemetryPipeline(db, alert_engine, influx)
    gateway = MqttGateway(cfg, pipeline)

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        gateway.start()
        if seed_demo:
            from .seed import seed

            seed(db, gateway)
        application.state.scan_task = asyncio.create_task(_offline_scan_loop(application))
        yield
        application.state.scan_task.cancel()
        try:
            await application.state.scan_task
        except asyncio.CancelledError:
            pass
        gateway.stop()
        db.close()

    async def _offline_scan_loop(application: FastAPI):
        while True:
            try:
                application.state.pipeline.scan_offline()
            except Exception as exc:  # pragma: no cover
                logger.warning("离线扫描异常: %s", exc)
            await asyncio.sleep(30)

    application = FastAPI(
        title=cfg.app_name,
        version=cfg.app_version,
        description="639 团队智慧物流监测调度系统：设备接入、状态监测、异常预警、全程溯源与调度管理。",
        lifespan=lifespan,
    )
    application.state.settings = cfg
    application.state.db = db
    application.state.alerts = alert_engine
    application.state.pipeline = pipeline
    application.state.gateway = gateway

    origins = [o.strip() for o in cfg.cors_origins.split(",")] if cfg.cors_origins != "*" else ["*"]
    application.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(auth.router)
    application.include_router(dashboard.router)
    application.include_router(devices.router)
    application.include_router(telemetry.router)
    application.include_router(alerts.router)
    application.include_router(shipments.router)

    if cfg.auth_required:
        @application.middleware("http")
        async def enforce_auth(request: Request, call_next):
            path = request.url.path
            if path.startswith("/api/") and not path.startswith("/api/auth/"):
                token = extract_token(request)
                if not token or not db.get_session_user(token):
                    return JSONResponse({"detail": "登录已过期，请重新登录"}, status_code=401)
            return await call_next(request)

    if WEB_DIR.is_dir():
        application.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")

        @application.get("/", include_in_schema=False)
        def index():
            return FileResponse(str(WEB_DIR / "index.html"))

        @application.get("/login", include_in_schema=False)
        def login_page():
            return FileResponse(str(WEB_DIR / "login.html"))

    return application


app = create_app(seed_demo=os.getenv("SEED_DEMO", "true").strip().lower() not in {"0", "false", "no"})
