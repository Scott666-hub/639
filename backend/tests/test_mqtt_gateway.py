"""MQTT 主题解析、消息处理与指令下发测试。"""

from __future__ import annotations

import json

from backend.app.alert_engine import AlertEngine
from backend.app.config import Settings
from backend.app.database import Database
from backend.app.mqtt_gateway import MemoryBroker, MqttGateway, parse_telemetry_topic
from backend.app.pipeline import TelemetryPipeline
from backend.app.timeseries import InfluxWriter


def test_parse_telemetry_topic():
    assert parse_telemetry_topic("639/v1/devices/ESP32-WH01-A01/telemetry") == "ESP32-WH01-A01"
    assert parse_telemetry_topic("639/v1/devices/STM32_01/telemetry") == "STM32_01"
    assert parse_telemetry_topic("639/v1/devices/ESP32-01/command") is None
    assert parse_telemetry_topic("other/v1/devices/ESP32-01/telemetry", "639/v1") is None


def test_gateway_handle_message_and_memory_broker(tmp_path):
    cfg = Settings(db_path=str(tmp_path / "mqtt.db"))
    db = Database(cfg.db_path)
    pipeline = TelemetryPipeline(db, AlertEngine(db, cfg), InfluxWriter(cfg))
    broker = MemoryBroker()
    gw = MqttGateway(cfg, pipeline, broker)

    topic = "639/v1/devices/ESP32-MQTT-01/telemetry"
    payload = json.dumps({"temperature": 48.0, "humidity": 55.0, "device_id": "FAKE-ID"})
    broker.publish(topic, payload)

    # 主题设备 ID 优先于载荷伪造字段
    assert db.get_device("ESP32-MQTT-01") is not None
    assert db.get_device("FAKE-ID") is None
    assert db.latest_telemetry("ESP32-MQTT-01")["temperature"] == 48.0
    assert any(a["rule"] == "temp_high" for a in db.list_alerts(device_id="ESP32-MQTT-01"))

    # 非法 JSON 与非法主题应被安全忽略
    assert gw.handle_message(topic, b"{bad json") is None
    assert gw.handle_message("639/v1/devices/ESP32-MQTT-01/command", b"{}") is None
    assert gw.publish_command("ESP32-MQTT-01", "reboot").endswith("/command")
    db.close()
