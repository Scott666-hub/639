#!/usr/bin/env python3
"""639 团队设备模拟器：模拟 ESP32/STM32 感知节点通过 MQTT 或 HTTP 上报遥测。

用法：
    python embedded/simulator/device_simulator.py --mode http --interval 2
    python embedded/simulator/device_simulator.py --mode mqtt --broker 127.0.0.1 --anomaly
"""

from __future__ import annotations

import argparse
import json
import math
import random
import time
import urllib.request
from datetime import datetime, timezone

DEFAULT_DEVICES = ["ESP32-WH01-A01", "ESP32-WH01-A02", "STM32-TRK-B01", "ESP32-LAST-C01"]


def make_frame(device_id: str, tick: int, anomaly: bool, rng: random.Random) -> dict:
    cold_chain = device_id in {"ESP32-WH01-A01", "ESP32-LAST-C01"}
    base_temp = 4.0 if cold_chain else 22.0
    wave = math.sin(tick / 8.0)
    frame = {
        "device_id": device_id,
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "temperature": round(base_temp + wave * 1.4 + rng.uniform(-0.3, 0.3), 2),
        "humidity": round(55 + wave * 5 + rng.uniform(-1.5, 1.5), 2),
        "battery": round(max(12, 95 - tick * 0.2), 1),
        "vibration": round(0.15 + rng.uniform(0, 0.2), 2),
        "light": round(280 + rng.uniform(0, 100), 1),
        "rssi": rng.randint(-88, -52),
        "cargo_status": "moving" if device_id.startswith("STM32") else "normal",
    }
    if anomaly and tick % 12 == 11:
        # 模拟冷链超温或剧烈震动，用于验证预警链路
        if cold_chain:
            frame["temperature"] = round(48 + rng.uniform(0, 3), 2)
            frame["cargo_status"] = "shock"
        else:
            frame["vibration"] = round(4.2 + rng.uniform(0, 1), 2)
            frame["cargo_status"] = "shock"
    return frame


def post_http(url: str, frame: dict) -> bool:
    """上报单帧遥测；后端短暂重启时重试，避免模拟器直接退出。"""
    req = urllib.request.Request(
        url, data=json.dumps(frame).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST",
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                resp.read()
            return True
        except (OSError, urllib.error.URLError) as exc:
            if attempt == 2:
                print(f"[639] 上报失败（{frame['device_id']}）：{exc}")
                return False
            time.sleep(0.5 * (attempt + 1))
    return False


def main() -> None:
    parser = argparse.ArgumentParser(description="Team 639 智慧物流设备模拟器")
    parser.add_argument("--mode", choices=["http", "mqtt"], default="http")
    parser.add_argument("--api-url", default="http://127.0.0.1:8000/api/telemetry")
    parser.add_argument("--broker", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=1883)
    parser.add_argument("--prefix", default="639/v1")
    parser.add_argument("--devices", default=",".join(DEFAULT_DEVICES))
    parser.add_argument("--interval", type=float, default=2.0)
    parser.add_argument("--count", type=int, default=0, help="0 表示持续运行")
    parser.add_argument("--anomaly", action="store_true", help="周期性注入越界数据")
    args = parser.parse_args()

    devices = [d.strip() for d in args.devices.split(",") if d.strip()]
    rng = random.Random(639)
    client = None
    if args.mode == "mqtt":
        import paho.mqtt.client as mqtt  # type: ignore

        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2) if hasattr(mqtt, "CallbackAPIVersion") else mqtt.Client()
        client.connect(args.broker, args.port, keepalive=60)
        client.loop_start()

    tick, sent = 0, 0
    try:
        while args.count == 0 or sent < args.count:
            for device_id in devices:
                frame = make_frame(device_id, tick, args.anomaly, rng)
                if client is not None:
                    topic = f"{args.prefix}/devices/{device_id}/telemetry"
                    client.publish(topic, json.dumps(frame), qos=1)
                else:
                    post_http(args.api_url, frame)
                sent += 1
                print(f"[639] {frame['device_id']} T={frame['temperature']}°C H={frame['humidity']}% BAT={frame['battery']}%")
            tick += 1
            if args.count and sent >= args.count:
                break
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\n模拟器已停止")
    finally:
        if client is not None:
            client.loop_stop()
            client.disconnect()


if __name__ == "__main__":
    main()
