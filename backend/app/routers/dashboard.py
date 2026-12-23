"""监控大屏总览接口。"""

from __future__ import annotations

from fastapi import APIRouter, Request

from ..models import iso, utcnow

router = APIRouter(tags=["监控看板"])


@router.get("/api/dashboard", summary="监控大屏总览数据")
def dashboard(request: Request):
    db = request.app.state.db
    stats = db.dashboard_stats()
    devices = db.list_devices()
    latest = {}
    for d in devices:
        record = db.latest_telemetry(d["device_id"])
        if record:
            latest[d["device_id"]] = record
    return {
        "server_time": iso(utcnow()),
        "stats": stats,
        "devices": devices,
        "latest_telemetry": latest,
        "open_alerts": db.list_alerts(status="open", limit=10),
        "recent_shipments": db.list_shipments()[:10],
        "mqtt_mode": "external" if request.app.state.settings.mqtt_enabled else "memory",
    }


@router.get("/health", summary="健康检查")
def health(request: Request):
    return {
        "status": "ok",
        "app": request.app.state.settings.app_name,
        "version": request.app.state.settings.app_version,
        "time": iso(utcnow()),
    }
