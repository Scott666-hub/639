"""领域数据模型：设备、遥测、告警、运单、溯源与调度。"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


class DeviceCreate(BaseModel):
    device_id: str = Field(..., min_length=2, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(..., min_length=1, max_length=100)
    device_type: Literal["ESP32", "STM32", "GATEWAY"] = "ESP32"
    warehouse: str = ""
    shipment_id: Optional[str] = None
    firmware: str = "1.0.0"
    latitude: Optional[float] = None
    longitude: Optional[float] = None

    @field_validator("latitude")
    @classmethod
    def check_lat(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and not (-90 <= v <= 90):
            raise ValueError("latitude 必须在 [-90, 90]")
        return v

    @field_validator("longitude")
    @classmethod
    def check_lon(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and not (-180 <= v <= 180):
            raise ValueError("longitude 必须在 [-180, 180]")
        return v


class Device(DeviceCreate):
    status: Literal["online", "offline"] = "offline"
    last_seen: Optional[str] = None
    created_at: str = Field(default_factory=lambda: iso(utcnow()))


class TelemetryIngest(BaseModel):
    """设备经 MQTT 或 HTTP 上报的一帧遥测数据。"""

    device_id: str = Field(..., min_length=2, max_length=64)
    ts: Optional[str] = None
    temperature: Optional[float] = Field(None, ge=-80, le=150)
    humidity: Optional[float] = Field(None, ge=0, le=100)
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)
    battery: Optional[float] = Field(None, ge=0, le=100)
    vibration: Optional[float] = Field(None, ge=0, le=50)
    light: Optional[float] = Field(None, ge=0, le=100000)
    rssi: Optional[int] = Field(None, ge=-120, le=0)
    cargo_status: Literal["normal", "moving", "shock", "open", "unknown"] = "unknown"
    source: Literal["mqtt", "http", "simulator"] = "mqtt"


class TelemetryRecord(TelemetryIngest):
    id: int
    ts: str = Field(default_factory=lambda: iso(utcnow()))


class AlertRule(BaseModel):
    rule_id: str
    metric: Literal["temperature", "humidity", "vibration", "battery", "offline", "geofence"]
    op: Literal["gt", "lt"]
    threshold: float
    severity: Literal["info", "warning", "critical"] = "warning"
    enabled: bool = True
    device_id: Optional[str] = None  # None 表示全局规则


class Alert(BaseModel):
    id: int
    device_id: str
    shipment_id: Optional[str] = None
    rule: str
    severity: Literal["info", "warning", "critical"]
    message: str
    value: Optional[float] = None
    threshold: Optional[float] = None
    status: Literal["open", "acknowledged", "resolved"] = "open"
    created_at: str = Field(default_factory=lambda: iso(utcnow()))
    acknowledged_at: Optional[str] = None


class AlertAck(BaseModel):
    status: Literal["acknowledged", "resolved"] = "acknowledged"
    operator: str = "系统值班员"


class ShipmentCreate(BaseModel):
    tracking_no: str = Field(..., min_length=4, max_length=64)
    goods_name: str = Field(..., min_length=1, max_length=120)
    origin: str = Field(..., min_length=1, max_length=120)
    destination: str = Field(..., min_length=1, max_length=120)
    weight_kg: float = Field(..., gt=0, le=100000)
    device_id: Optional[str] = None
    driver: str = ""
    vehicle_plate: str = ""
    priority: Literal["normal", "urgent", "cold_chain"] = "normal"


class Shipment(ShipmentCreate):
    id: int
    status: Literal["created", "in_transit", "delivered", "exception"] = "created"
    created_at: str = Field(default_factory=lambda: iso(utcnow()))
    updated_at: str = Field(default_factory=lambda: iso(utcnow()))
    events: list["TraceEvent"] = Field(default_factory=list)


class TraceEventIn(BaseModel):
    step: Literal["入库", "出库", "装车", "中转", "配送", "签收", "异常"]
    location: str = Field(..., min_length=1, max_length=120)
    description: str = ""
    operator: str = ""


class TraceEvent(TraceEventIn):
    id: int
    shipment_id: str
    ts: str = Field(default_factory=lambda: iso(utcnow()))


class DispatchCreate(BaseModel):
    shipment_id: str
    driver: str = Field(..., min_length=1, max_length=60)
    vehicle_plate: str = Field(..., min_length=1, max_length=30)
    route: str = ""
    estimated_hours: float = Field(1.0, gt=0, le=720)


class DispatchOrder(DispatchCreate):
    id: int
    status: Literal["assigned", "in_progress", "completed"] = "assigned"
    created_at: str = Field(default_factory=lambda: iso(utcnow()))


class CommandOut(BaseModel):
    """平台下发给设备的控制指令。"""

    device_id: str
    command: Literal["set_report_interval", "set_threshold", "reboot", "locate", "buzzer"]
    params: dict = Field(default_factory=dict)


Shipment.model_rebuild()
