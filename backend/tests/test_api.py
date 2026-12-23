"""REST API 端到端测试。"""

from __future__ import annotations


def test_health_and_dashboard(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    d = client.get("/api/dashboard").json()
    assert "stats" in d and "devices" in d
    assert d["mqtt_mode"] == "memory"


def test_device_crud(client):
    payload = {
        "device_id": "ESP32-TEST-01", "name": "测试终端", "device_type": "ESP32",
        "warehouse": "A区智慧仓", "firmware": "1.0.0",
    }
    r = client.post("/api/devices", json=payload)
    assert r.status_code == 201
    assert r.json()["status"] == "offline"
    assert client.get("/api/devices/ESP32-TEST-01").json()["name"] == "测试终端"
    assert len(client.get("/api/devices?warehouse=A区智慧仓").json()) == 1
    cmd = client.post("/api/devices/ESP32-TEST-01/command", json={"command": "locate", "params": {}})
    assert cmd.status_code == 200
    assert cmd.json()["topic"] == "639/v1/devices/ESP32-TEST-01/command"
    assert client.delete("/api/devices/ESP32-TEST-01").json()["deleted"] is True
    assert client.get("/api/devices/ESP32-TEST-01").status_code == 404


def test_telemetry_ingest_and_stats(client):
    for i in range(3):
        r = client.post("/api/telemetry", json={
            "device_id": "ESP32-TEST-02", "temperature": 10 + i, "humidity": 50,
            "battery": 90, "vibration": 0.2, "source": "simulator",
        })
        assert r.status_code == 201
    assert client.get("/api/devices/ESP32-TEST-02").json()["status"] == "online"
    rows = client.get("/api/telemetry?device_id=ESP32-TEST-02").json()
    assert len(rows) == 3
    stats = client.get("/api/telemetry/stats?device_id=ESP32-TEST-02").json()["metrics"]
    assert stats["temperature"]["min"] == 10
    assert stats["temperature"]["max"] == 12
    assert stats["temperature"]["avg"] == 11


def test_alert_generation_and_ack(client):
    r = client.post("/api/telemetry", json={
        "device_id": "ESP32-TEST-03", "temperature": 52.0, "vibration": 4.5, "battery": 10.0,
    })
    assert r.status_code == 201
    rules = {a["rule"] for a in r.json()["alerts"]}
    assert {"temp_high", "vibration_shock", "battery_low"}.issubset(rules)
    alerts = client.get("/api/alerts?status=open").json()
    assert len(alerts) >= 3
    ack = client.post(f"/api/alerts/{alerts[0]['id']}/ack", json={"status": "acknowledged"})
    assert ack.status_code == 200
    assert ack.json()["status"] == "acknowledged"
    # 自定义规则阈值
    upd = client.put("/api/alerts/rules/temp_high", json={
        "rule_id": "temp_high", "metric": "temperature", "op": "gt",
        "threshold": 60.0, "severity": "critical", "enabled": True,
    })
    assert upd.status_code == 200
    assert upd.json()["threshold"] == 60.0


def test_shipment_trace_and_dispatch(client):
    create = client.post("/api/shipments", json={
        "tracking_no": "SF639TEST0001", "goods_name": "冷链试剂", "origin": "北京仓",
        "destination": "天津医院", "weight_kg": 45.5, "device_id": "ESP32-TEST-04",
        "priority": "cold_chain",
    })
    assert create.status_code == 201
    assert create.json()["events"][0]["step"] == "入库"
    ev = client.post("/api/shipments/SF639TEST0001/events", json={
        "step": "装车", "location": "北京仓", "description": "冷链装车", "operator": "张师傅",
    })
    assert ev.status_code == 201
    trace = client.get("/api/shipments/SF639TEST0001/trace").json()
    assert [e["step"] for e in trace["events"]] == ["入库", "装车"]
    disp = client.post("/api/dispatch", json={
        "shipment_id": "SF639TEST0001", "driver": "李师傅", "vehicle_plate": "京A·63999",
        "route": "北京仓 → 天津医院", "estimated_hours": 3.5,
    })
    assert disp.status_code == 201
    assert client.get("/api/shipments/SF639TEST0001").json()["status"] == "in_transit"
    assert len(client.get("/api/dispatch").json()) == 1

    # 删除指定调度单需管理员令牌：撤销运单指派并恢复为未调度
    admin_headers = {"Authorization": "Bearer " + client.post(
        "/api/auth/login", json={"username": "admin", "password": "639@2026"}
    ).json()["token"]}
    dispatch_id = disp.json()["id"]
    assert client.delete(f"/api/dispatch/{dispatch_id}").status_code == 401
    deleted = client.delete(f"/api/dispatch/{dispatch_id}", headers=admin_headers)
    assert deleted.status_code == 200
    assert deleted.json()["deleted"]["shipment_id"] == "SF639TEST0001"
    assert client.get("/api/dispatch").json() == []
    shipment = client.get("/api/shipments/SF639TEST0001").json()
    assert shipment["status"] == "created"
    assert shipment["driver"] == "" and shipment["vehicle_plate"] == ""
    # 再次删除同一调度单返回 404
    assert client.delete(f"/api/dispatch/{dispatch_id}", headers=admin_headers).status_code == 404
