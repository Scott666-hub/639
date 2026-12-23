"""异常预警引擎：基于规则表的阈值判定与冷却去重。"""

from __future__ import annotations

from datetime import timedelta
from typing import Any, Optional

from .config import Settings
from .database import Database
from .models import iso, utcnow

METRIC_LABELS = {
    "temperature": "温度",
    "humidity": "湿度",
    "vibration": "震动",
    "battery": "电量",
    "offline": "离线时长",
    "geofence": "电子围栏",
}

UNITS = {
    "temperature": "°C",
    "humidity": "%RH",
    "vibration": "g",
    "battery": "%",
    "offline": "s",
}


class AlertEngine:
    def __init__(self, db: Database, settings: Settings):
        self.db = db
        self.settings = settings

    def evaluate(self, telemetry: dict[str, Any]) -> list[dict[str, Any]]:
        """对一帧遥测数据评估所有启用规则，返回新生成的告警。"""
        device_id = telemetry["device_id"]
        device = self.db.get_device(device_id)
        shipment_id = (device or {}).get("shipment_id")
        now = utcnow()
        cooldown_since = iso(now - timedelta(seconds=self.settings.alert_cooldown_seconds))
        emitted: list[dict[str, Any]] = []

        for rule in self.db.list_rules():
            if not rule["enabled"]:
                continue
            if rule["device_id"] and rule["device_id"] != device_id:
                continue
            metric = rule["metric"]
            if metric == "offline":
                continue  # 离线告警由 scan_offline_devices 统一扫描
            value = telemetry.get(metric)
            if value is None:
                continue
            threshold = float(rule["threshold"])
            hit = (float(value) > threshold) if rule["op"] == "gt" else (float(value) < threshold)
            if not hit:
                continue
            rule_id = rule["rule_id"]
            if self.db.has_recent_alert(device_id, rule_id, cooldown_since):
                continue
            label = METRIC_LABELS.get(metric, metric)
            unit = UNITS.get(metric, "")
            op_text = "高于" if rule["op"] == "gt" else "低于"
            alert = {
                "device_id": device_id,
                "shipment_id": shipment_id,
                "rule": rule_id,
                "severity": rule["severity"],
                "message": f"设备 {device_id} {label} {value:.1f}{unit} {op_text}阈值 {threshold:.1f}{unit}",
                "value": float(value),
                "threshold": threshold,
                "status": "open",
                "created_at": iso(now),
                "acknowledged_at": None,
            }
            alert["id"] = self.db.insert_alert(alert)
            emitted.append(alert)
        return emitted

    def scan_offline_devices(self) -> list[dict[str, Any]]:
        """扫描超时未上报的设备，生成离线告警并更新设备状态。"""
        now = utcnow()
        timeout = self.settings.offline_seconds
        cutoff = iso(now - timedelta(seconds=timeout))
        cooldown_since = iso(now - timedelta(seconds=self.settings.alert_cooldown_seconds))
        stale_count = self.db.mark_stale_devices_offline(cutoff)
        rule = next((r for r in self.db.list_rules() if r["rule_id"] == "device_offline"), None)
        if not rule or not rule["enabled"]:
            return []

        emitted: list[dict[str, Any]] = []
        for device in self.db.list_devices():
            if device["status"] != "offline":
                continue
            last_seen = device.get("last_seen")
            if last_seen is None:
                continue  # 从未上线过的设备不误报离线
            if self.db.has_recent_alert(device["device_id"], "device_offline", cooldown_since):
                continue
            alert = {
                "device_id": device["device_id"],
                "shipment_id": device.get("shipment_id"),
                "rule": "device_offline",
                "severity": rule["severity"],
                "message": f"设备 {device['device_id']} 超过 {timeout} 秒未上报数据，疑似离线",
                "value": float(timeout),
                "threshold": float(timeout),
                "status": "open",
                "created_at": iso(now),
                "acknowledged_at": None,
            }
            alert["id"] = self.db.insert_alert(alert)
            emitted.append(alert)
        return emitted
