"""可选时序数据库写入器（InfluxDB 2.x Line Protocol）。

未配置 INFLUXDB_URL 时为空操作；写入失败只记录日志，不影响主链路。
"""

from __future__ import annotations

import logging
import urllib.error
import urllib.request
from typing import Any

from .config import Settings

logger = logging.getLogger(__name__)

NUMERIC_FIELDS = ("temperature", "humidity", "battery", "vibration", "light", "rssi")


class InfluxWriter:
    def __init__(self, settings: Settings):
        self.url = settings.influxdb_url.rstrip("/")
        self.token = settings.influxdb_token
        self.org = settings.influxdb_org
        self.bucket = settings.influxdb_bucket
        self.enabled = bool(self.url and self.token)

    def write_telemetry(self, record: dict[str, Any]) -> bool:
        if not self.enabled:
            return False
        fields = []
        for key in NUMERIC_FIELDS:
            value = record.get(key)
            if value is not None:
                fields.append(f"{key}={float(value)}")
        if record.get("cargo_status"):
            fields.append(f'cargo_status="{record["cargo_status"]}"')
        if not fields:
            return False
        device_id = str(record["device_id"]).replace(" ", "\\ ")
        tags = [f"device_id={device_id}"]
        if record.get("source"):
            tags.append(f"source={record['source']}")
        line = f"telemetry,{','.join(tags)} {','.join(fields)}"
        endpoint = f"{self.url}/api/v2/write?org={self.org}&bucket={self.bucket}&precision=s"
        req = urllib.request.Request(
            endpoint,
            data=line.encode("utf-8"),
            headers={"Authorization": f"Token {self.token}", "Content-Type": "text/plain"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=3) as resp:
                return 200 <= resp.status < 300
        except (urllib.error.URLError, OSError) as exc:
            logger.warning("InfluxDB 写入失败（已忽略，本地 SQLite 仍已保存）: %s", exc)
            return False
