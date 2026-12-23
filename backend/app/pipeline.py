"""遥测数据管道：统一处理 MQTT / HTTP / 模拟器上报。"""

from __future__ import annotations

import logging
from typing import Any, Optional

from .alert_engine import AlertEngine
from .database import Database
from .models import TelemetryIngest, iso, utcnow
from .timeseries import InfluxWriter

logger = logging.getLogger(__name__)


class TelemetryPipeline:
    def __init__(self, db: Database, alerts: AlertEngine, influx: InfluxWriter):
        self.db = db
        self.alerts = alerts
        self.influx = influx

    def ingest(self, payload: TelemetryIngest) -> dict[str, Any]:
        """解析、落库并触发预警评估。"""
        ts = payload.ts or iso(utcnow())
        device_id = payload.device_id
        device = self.db.get_device(device_id)
        if device is None:
            # 即插即用：未预先登记的设备首次上报时自动建档
            device = self.db.upsert_device({
                "device_id": device_id,
                "name": f"自动接入设备 {device_id}",
                "device_type": "ESP32",
                "warehouse": "未分配",
                "shipment_id": None,
                "firmware": "auto",
                "latitude": payload.latitude,
                "longitude": payload.longitude,
                "created_at": iso(utcnow()),
            })
            logger.info("自动登记新设备: %s", device_id)

        record = payload.model_dump(exclude_none=True)
        record["ts"] = ts
        record_id = self.db.insert_telemetry(record)
        self.db.touch_device(device_id, ts, payload.latitude, payload.longitude)
        self.influx.write_telemetry(record)
        new_alerts = self.alerts.evaluate(record)
        return {
            "record_id": record_id,
            "device_id": device_id,
            "ts": ts,
            "alerts": new_alerts,
        }

    def ingest_dict(self, raw: dict[str, Any], source: str = "mqtt") -> dict[str, Any]:
        """将任意字典转换为 TelemetryIngest 后入库。"""
        payload = TelemetryIngest(**raw)
        payload.source = source  # type: ignore[assignment]
        return self.ingest(payload)

    def scan_offline(self) -> list[dict[str, Any]]:
        return self.alerts.scan_offline_devices()

    def get_latest(self, device_id: str) -> Optional[dict[str, Any]]:
        return self.db.latest_telemetry(device_id)
