"""演示数据初始化：设备、运单、溯源链、调度与历史遥测。"""

from __future__ import annotations

import json
import math
import random
from datetime import timedelta

from .database import Database
from .models import iso, utcnow
from .mqtt_gateway import MqttGateway

DEMO_DEVICES = [
    ("ESP32-WH01-A01", "A区冷链温湿度终端", "ESP32", "A区智慧仓", "SF63920260001", "2.3.0", 39.9042, 116.4074),
    ("ESP32-WH01-A02", "A区货架震动监测节点", "ESP32", "A区智慧仓", "SF63920260001", "2.3.0", 39.9045, 116.4080),
    ("STM32-TRK-B01", "干线运输定位终端", "STM32", "在途", "SF63920260002", "2.1.0", 31.2304, 121.4737),
    ("ESP32-LAST-C01", "末端配送保温箱节点", "ESP32", "末端配送", "SF63920260003", "2.3.0", 30.5728, 104.0668),
]


def seed(db: Database, gateway: MqttGateway | None = None) -> None:
    """幂等填充演示数据；已有数据时直接返回。"""
    if db.list_devices():
        return
    now = utcnow()
    for device_id, name, dtype, warehouse, shipment_id, fw, lat, lon in DEMO_DEVICES:
        db.upsert_device({
            "device_id": device_id,
            "name": name,
            "device_type": dtype,
            "warehouse": warehouse,
            "shipment_id": shipment_id,
            "firmware": fw,
            "latitude": lat,
            "longitude": lon,
            "created_at": iso(now - timedelta(days=3)),
        })

    shipments = [
        ("SF63920260001", "生鲜冷链-车厘子", "北京新发地仓", "北京朝阳配送站", 480.0, "ESP32-WH01-A01", "王建国", "京A·63901", "cold_chain"),
        ("SF63920260002", "电子元器件", "上海松江仓", "杭州滨江仓", 1250.0, "STM32-TRK-B01", "李海涛", "沪B·63902", "urgent"),
        ("SF63920260003", "医药冷链试剂", "成都高新仓", "成都武侯医院", 86.0, "ESP32-LAST-C01", "赵敏", "川A·63903", "cold_chain"),
    ]
    for tracking_no, goods, origin, dest, weight, device_id, driver, plate, priority in shipments:
        db.create_shipment({
            "tracking_no": tracking_no, "goods_name": goods, "origin": origin,
            "destination": dest, "weight_kg": weight, "device_id": device_id,
            "driver": driver, "vehicle_plate": plate, "priority": priority,
            "created_at": iso(now - timedelta(days=2)), "updated_at": iso(now),
        })
        # 运单状态与溯源事件
        db.update_shipment_status(tracking_no, "in_transit")
        steps = [
            ("入库", origin, f"{goods} 完成入库质检与 RFID 绑定", "仓管员", timedelta(days=2)),
            ("出库", origin, "复核完成，出库装车", "仓管员", timedelta(days=1, hours=20)),
            ("装车", origin, f"绑定监测终端 {device_id}，司机 {driver} 发车", "调度员", timedelta(days=1, hours=18)),
            ("中转", "区域分拨中心", "途中中转扫描，环境数据正常", "分拨员", timedelta(hours=6)),
        ]
        for step, loc, desc, operator, delta in steps:
            db.add_trace_event({
                "shipment_id": tracking_no, "step": step, "location": loc,
                "description": desc, "operator": operator, "ts": iso(now - delta),
            })
        db.create_dispatch({
            "shipment_id": tracking_no, "driver": driver, "vehicle_plate": plate,
            "route": f"{origin} → {dest}", "estimated_hours": 8.5,
            "created_at": iso(now - timedelta(days=1, hours=18)),
        })

    # 生成近 24 小时遥测曲线（每 30 分钟一帧）
    rng = random.Random(639)
    for i in range(48):
        ts = iso(now - timedelta(minutes=30 * (47 - i)))
        wave = math.sin(i / 6.0)
        for idx, (device_id, *_rest) in enumerate(DEMO_DEVICES):
            base_temp = 4.0 if idx in (0, 3) else 22.0
            record = {
                "device_id": device_id,
                "ts": ts,
                "temperature": round(base_temp + wave * 1.5 + rng.uniform(-0.4, 0.4), 2),
                "humidity": round(55 + wave * 6 + rng.uniform(-2, 2), 2),
                "battery": round(max(18, 96 - i * 0.35 - idx * 4), 1),
                "vibration": round(0.15 + rng.uniform(0, 0.25), 2),
                "light": round(300 + rng.uniform(0, 120), 1),
                "rssi": rng.randint(-85, -55),
                "cargo_status": "moving" if idx >= 2 else "normal",
                "source": "simulator",
            }
            db.insert_telemetry(record)
            db.touch_device(device_id, ts, record.get("latitude"), record.get("longitude"))
    # 给干线终端补一条冷链高温异常告警，便于演示告警中心
    if gateway:
        gateway.publish_command("ESP32-WH01-A01", "set_report_interval", {"seconds": 60})
