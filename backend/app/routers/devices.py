"""设备管理接口。"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Query
from pydantic import BaseModel

from ..models import Device, DeviceCreate

router = APIRouter(prefix="/api/devices", tags=["设备管理"])


class CommandIn(BaseModel):
    command: Literal["set_report_interval", "set_threshold", "reboot", "locate", "buzzer"]
    params: dict = {}


@router.get("", response_model=list[Device], summary="设备列表")
def list_devices(
    request: Request,
    status: str | None = Query(None, pattern="^(online|offline)$"),
    warehouse: str | None = None,
):
    return request.app.state.db.list_devices(status=status, warehouse=warehouse)


@router.post("", response_model=Device, status_code=201, summary="登记/更新设备")
def create_device(request: Request, body: DeviceCreate):
    from ..models import iso, utcnow

    data = body.model_dump()
    data["created_at"] = iso(utcnow())
    return request.app.state.db.upsert_device(data)


@router.get("/{device_id}", response_model=Device, summary="设备详情")
def get_device(request: Request, device_id: str):
    device = request.app.state.db.get_device(device_id)
    if not device:
        raise HTTPException(404, f"设备不存在: {device_id}")
    return device


@router.get("/{device_id}/telemetry", summary="设备最新遥测与历史")
def get_device_telemetry(request: Request, device_id: str, limit: int = Query(50, ge=1, le=500)):
    db = request.app.state.db
    if not db.get_device(device_id):
        raise HTTPException(404, f"设备不存在: {device_id}")
    return {
        "latest": db.latest_telemetry(device_id),
        "history": db.query_telemetry(device_id=device_id, limit=limit),
    }


@router.post("/{device_id}/command", summary="向设备下发控制指令")
def send_command(request: Request, device_id: str, body: CommandIn):
    db = request.app.state.db
    if not db.get_device(device_id):
        raise HTTPException(404, f"设备不存在: {device_id}")
    topic = request.app.state.gateway.publish_command(device_id, body.command, body.params)
    return {"device_id": device_id, "command": body.command, "params": body.params, "topic": topic, "sent": True}


@router.delete("/{device_id}", summary="删除设备")
def delete_device(request: Request, device_id: str):
    if not request.app.state.db.delete_device(device_id):
        raise HTTPException(404, f"设备不存在: {device_id}")
    return {"deleted": True, "device_id": device_id}
