"""MQTT 接入网关：支持外接 EMQX/Mosquitto，也支持进程内内存总线。

话题规范（详见 docs/MQTT_PROTOCOL.md）：
  上行  {prefix}/devices/{device_id}/telemetry
  下行  {prefix}/devices/{device_id}/command
  在线  {prefix}/devices/{device_id}/status
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Callable, Optional

from .config import Settings
from .pipeline import TelemetryPipeline

logger = logging.getLogger(__name__)


def parse_telemetry_topic(topic: str, prefix: str = "639/v1") -> Optional[str]:
    """从遥测主题中提取 device_id，不匹配返回 None。"""
    pattern = rf"^{re.escape(prefix)}/devices/([A-Za-z0-9_-]+)/telemetry$"
    match = re.match(pattern, topic.strip())
    return match.group(1) if match else None


class MemoryBroker:
    """零外部依赖的进程内消息总线，供本地演示与单元测试使用。"""

    def __init__(self) -> None:
        self._handlers: list[Callable[[str, bytes], None]] = []

    def subscribe(self, handler: Callable[[str, bytes], None]) -> None:
        self._handlers.append(handler)

    def publish(self, topic: str, payload: str | bytes) -> None:
        data = payload.encode("utf-8") if isinstance(payload, str) else payload
        for handler in list(self._handlers):
            handler(topic, data)


class MqttGateway:
    def __init__(self, settings: Settings, pipeline: TelemetryPipeline, broker: Optional[MemoryBroker] = None):
        self.settings = settings
        self.pipeline = pipeline
        self.broker = broker or MemoryBroker()
        self.broker.subscribe(self.handle_message)
        self._client: Any = None
        self._started = False

    @property
    def telemetry_topic(self) -> str:
        return f"{self.settings.mqtt_topic_prefix}/devices/+/telemetry"

    @property
    def command_topic(self) -> str:
        return f"{self.settings.mqtt_topic_prefix}/devices/{{device_id}}/command"

    def handle_message(self, topic: str, payload: bytes | str) -> Optional[dict[str, Any]]:
        """解析 MQTT 消息并送入遥测管道。"""
        device_id = parse_telemetry_topic(topic, self.settings.mqtt_topic_prefix)
        if not device_id:
            logger.debug("忽略非遥测主题: %s", topic)
            return None
        try:
            raw = json.loads(payload.decode("utf-8") if isinstance(payload, bytes) else payload)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            logger.warning("非法 MQTT JSON 载荷 (%s): %s", topic, exc)
            return None
        if not isinstance(raw, dict):
            logger.warning("MQTT 载荷必须为 JSON 对象: %s", topic)
            return None
        raw.setdefault("device_id", device_id)
        raw["device_id"] = device_id  # 以主题中的设备 ID 为准，防止伪造
        try:
            return self.pipeline.ingest_dict(raw, source="mqtt")
        except Exception as exc:
            logger.warning("遥测数据校验失败 (%s): %s", topic, exc)
            return None

    def publish_command(self, device_id: str, command: str, params: Optional[dict[str, Any]] = None) -> str:
        topic = self.command_topic.format(device_id=device_id)
        message = json.dumps({"command": command, "params": params or {}}, ensure_ascii=False)
        if self._client is not None:
            self._client.publish(topic, message, qos=1)
        else:
            logger.info("本地指令下发 %s -> %s", topic, message)
        return topic

    def start(self) -> None:
        if self._started:
            return
        if not self.settings.mqtt_enabled:
            logger.info("MQTT 外部 Broker 未启用，使用进程内内存总线")
            self._started = True
            return
        try:
            import paho.mqtt.client as mqtt  # type: ignore
        except ImportError:
            logger.warning("未安装 paho-mqtt，回退到进程内内存总线")
            self._started = True
            return
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2) if hasattr(mqtt, "CallbackAPIVersion") else mqtt.Client()
        if self.settings.mqtt_username:
            client.username_pw_set(self.settings.mqtt_username, self.settings.mqtt_password)

        def on_connect(c: Any, userdata: Any, flags: Any, reason_code: Any, properties: Any = None) -> None:
            c.subscribe(self.telemetry_topic, qos=1)
            logger.info("已连接 MQTT Broker，订阅 %s", self.telemetry_topic)

        def on_message(c: Any, userdata: Any, msg: Any) -> None:
            self.handle_message(msg.topic, msg.payload)

        client.on_connect = on_connect
        client.on_message = on_message
        try:
            client.connect(self.settings.mqtt_broker_host, self.settings.mqtt_broker_port, keepalive=60)
            client.loop_start()
            self._client = client
            self._started = True
        except OSError as exc:
            logger.warning("MQTT Broker 连接失败，使用内存总线: %s", exc)
            self._started = True

    def stop(self) -> None:
        if self._client is not None:
            self._client.loop_stop()
            self._client.disconnect()
            self._client = None
        self._started = False
