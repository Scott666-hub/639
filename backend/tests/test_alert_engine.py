"""预警引擎与离线扫描测试。"""

from __future__ import annotations

from datetime import timedelta

from backend.app.alert_engine import AlertEngine
from backend.app.config import Settings
from backend.app.database import Database
from backend.app.models import iso, utcnow
from backend.app.pipeline import TelemetryPipeline
from backend.app.timeseries import InfluxWriter


def test_alert_cooldown_and_offline_scan(tmp_path):
    cfg = Settings(db_path=str(tmp_path / "alert.db"), offline_seconds=60, alert_cooldown_seconds=180)
    db = Database(cfg.db_path)
    engine = AlertEngine(db, cfg)
    pipeline = TelemetryPipeline(db, engine, InfluxWriter(cfg))

    frame = {"device_id": "ESP32-ALERT-01", "temperature": 50.0, "battery": 80.0}
    first = pipeline.ingest_dict(frame)
    assert len(first["alerts"]) == 1
    second = pipeline.ingest_dict(frame)
    assert second["alerts"] == []  # 冷却期内不重复告警

    # 模拟设备超时未上报
    old_ts = iso(utcnow() - timedelta(seconds=300))
    db.touch_device("ESP32-ALERT-01", old_ts)
    offline_alerts = engine.scan_offline_devices()
    assert len(offline_alerts) == 1
    assert offline_alerts[0]["rule"] == "device_offline"
    assert db.get_device("ESP32-ALERT-01")["status"] == "offline"
    assert engine.scan_offline_devices() == []  # 冷却去重
    db.close()
