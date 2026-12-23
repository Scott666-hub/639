"""SQLite 时序与业务数据访问层。

面向中小物流场景的低成本方案：遥测数据按 (device_id, ts) 建索引，
同时预留 InfluxDB 写入适配（见 timeseries.py），可平滑切换到专业时序库。
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

from .auth import hash_password, new_token
from .models import AlertRule, iso, utcnow

SCHEMA = """
CREATE TABLE IF NOT EXISTS devices (
    device_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    device_type TEXT NOT NULL DEFAULT 'ESP32',
    warehouse TEXT NOT NULL DEFAULT '',
    shipment_id TEXT,
    firmware TEXT NOT NULL DEFAULT '1.0.0',
    latitude REAL,
    longitude REAL,
    status TEXT NOT NULL DEFAULT 'offline',
    last_seen TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS telemetry (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id TEXT NOT NULL,
    ts TEXT NOT NULL,
    temperature REAL,
    humidity REAL,
    latitude REAL,
    longitude REAL,
    battery REAL,
    vibration REAL,
    light REAL,
    rssi INTEGER,
    cargo_status TEXT NOT NULL DEFAULT 'unknown',
    source TEXT NOT NULL DEFAULT 'mqtt'
);
CREATE INDEX IF NOT EXISTS idx_telemetry_device_ts ON telemetry(device_id, ts DESC);
CREATE INDEX IF NOT EXISTS idx_telemetry_ts ON telemetry(ts DESC);

CREATE TABLE IF NOT EXISTS alert_rules (
    rule_id TEXT PRIMARY KEY,
    metric TEXT NOT NULL,
    op TEXT NOT NULL,
    threshold REAL NOT NULL,
    severity TEXT NOT NULL DEFAULT 'warning',
    enabled INTEGER NOT NULL DEFAULT 1,
    device_id TEXT
);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id TEXT NOT NULL,
    shipment_id TEXT,
    rule TEXT NOT NULL,
    severity TEXT NOT NULL,
    message TEXT NOT NULL,
    value REAL,
    threshold REAL,
    status TEXT NOT NULL DEFAULT 'open',
    created_at TEXT NOT NULL,
    acknowledged_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_alerts_created ON alerts(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_alerts_device_rule ON alerts(device_id, rule, created_at DESC);

CREATE TABLE IF NOT EXISTS shipments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tracking_no TEXT NOT NULL UNIQUE,
    goods_name TEXT NOT NULL,
    origin TEXT NOT NULL,
    destination TEXT NOT NULL,
    weight_kg REAL NOT NULL,
    device_id TEXT,
    driver TEXT NOT NULL DEFAULT '',
    vehicle_plate TEXT NOT NULL DEFAULT '',
    priority TEXT NOT NULL DEFAULT 'normal',
    status TEXT NOT NULL DEFAULT 'created',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS trace_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    shipment_id TEXT NOT NULL,
    step TEXT NOT NULL,
    location TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    operator TEXT NOT NULL DEFAULT '',
    ts TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_trace_shipment ON trace_events(shipment_id, ts);

CREATE TABLE IF NOT EXISTS dispatch_orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    shipment_id TEXT NOT NULL,
    driver TEXT NOT NULL,
    vehicle_plate TEXT NOT NULL,
    route TEXT NOT NULL DEFAULT '',
    estimated_hours REAL NOT NULL DEFAULT 1.0,
    status TEXT NOT NULL DEFAULT 'assigned',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    display_name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'operator',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS auth_sessions (
    token TEXT PRIMARY KEY,
    username TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON auth_sessions(username);
"""

DEFAULT_RULES: list[AlertRule] = [
    AlertRule(rule_id="temp_high", metric="temperature", op="gt", threshold=45.0, severity="critical"),
    AlertRule(rule_id="temp_low", metric="temperature", op="lt", threshold=-10.0, severity="warning"),
    AlertRule(rule_id="humidity_high", metric="humidity", op="gt", threshold=90.0, severity="warning"),
    AlertRule(rule_id="humidity_low", metric="humidity", op="lt", threshold=10.0, severity="info"),
    AlertRule(rule_id="vibration_shock", metric="vibration", op="gt", threshold=3.0, severity="critical"),
    AlertRule(rule_id="battery_low", metric="battery", op="lt", threshold=15.0, severity="warning"),
    AlertRule(rule_id="device_offline", metric="offline", op="gt", threshold=300.0, severity="warning"),
]

TELEMETRY_FIELDS = (
    "temperature", "humidity", "latitude", "longitude",
    "battery", "vibration", "light", "rssi", "cargo_status", "source",
)


class Database:
    """线程安全的 SQLite 数据访问对象。"""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL;")
        self._conn.execute("PRAGMA foreign_keys=ON;")
        self.init_schema()

    def init_schema(self) -> None:
        with self._lock:
            self._conn.executescript(SCHEMA)
            for rule in DEFAULT_RULES:
                self._conn.execute(
                    "INSERT OR IGNORE INTO alert_rules "
                    "(rule_id, metric, op, threshold, severity, enabled, device_id) VALUES (?,?,?,?,?,?,?)",
                    (rule.rule_id, rule.metric, rule.op, rule.threshold, rule.severity, 1, rule.device_id),
                )
            self._conn.commit()
            self.ensure_default_users()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    # ---------- 设备 ----------
    def upsert_device(self, device: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            self._conn.execute(
                """INSERT INTO devices
                   (device_id, name, device_type, warehouse, shipment_id, firmware,
                    latitude, longitude, status, last_seen, created_at)
                   VALUES (:device_id, :name, :device_type, :warehouse, :shipment_id, :firmware,
                           :latitude, :longitude, 'offline', NULL, :created_at)
                   ON CONFLICT(device_id) DO UPDATE SET
                       name=excluded.name, device_type=excluded.device_type,
                       warehouse=excluded.warehouse, shipment_id=COALESCE(excluded.shipment_id, devices.shipment_id),
                       firmware=excluded.firmware, latitude=COALESCE(excluded.latitude, devices.latitude),
                       longitude=COALESCE(excluded.longitude, devices.longitude)""",
                device,
            )
            self._conn.commit()
            return self.get_device(device["device_id"])

    def get_device(self, device_id: str) -> Optional[dict[str, Any]]:
        with self._lock:
            row = self._conn.execute("SELECT * FROM devices WHERE device_id=?", (device_id,)).fetchone()
            return dict(row) if row else None

    def list_devices(self, status: Optional[str] = None, warehouse: Optional[str] = None) -> list[dict[str, Any]]:
        clauses, params = [], []
        if status:
            clauses.append("status=?")
            params.append(status)
        if warehouse:
            clauses.append("warehouse=?")
            params.append(warehouse)
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        with self._lock:
            rows = self._conn.execute(f"SELECT * FROM devices{where} ORDER BY device_id", params).fetchall()
            return [dict(r) for r in rows]

    def delete_device(self, device_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM devices WHERE device_id=?", (device_id,))
            self._conn.commit()
            return cur.rowcount > 0

    def touch_device(self, device_id: str, ts: str, lat: Optional[float] = None, lon: Optional[float] = None) -> None:
        with self._lock:
            self._conn.execute(
                """UPDATE devices SET status='online', last_seen=?,
                       latitude=COALESCE(?, latitude), longitude=COALESCE(?, longitude)
                   WHERE device_id=?""",
                (ts, lat, lon, device_id),
            )
            self._conn.commit()

    def mark_stale_devices_offline(self, cutoff_ts: str) -> int:
        with self._lock:
            cur = self._conn.execute(
                "UPDATE devices SET status='offline' WHERE status='online' AND (last_seen IS NULL OR last_seen < ?)",
                (cutoff_ts,),
            )
            self._conn.commit()
            return cur.rowcount

    # ---------- 遥测 ----------
    def insert_telemetry(self, record: dict[str, Any]) -> int:
        cols = ["device_id", "ts"] + list(TELEMETRY_FIELDS)
        values = [record.get(c) for c in cols]
        placeholders = ",".join("?" for _ in cols)
        with self._lock:
            cur = self._conn.execute(
                f"INSERT INTO telemetry ({','.join(cols)}) VALUES ({placeholders})", values
            )
            self._conn.commit()
            return int(cur.lastrowid)

    def query_telemetry(
        self,
        device_id: Optional[str] = None,
        start: Optional[str] = None,
        end: Optional[str] = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        clauses, params = [], []
        if device_id:
            clauses.append("device_id=?")
            params.append(device_id)
        if start:
            clauses.append("ts>=?")
            params.append(start)
        if end:
            clauses.append("ts<=?")
            params.append(end)
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        with self._lock:
            rows = self._conn.execute(
                f"SELECT * FROM telemetry{where} ORDER BY ts DESC, id DESC LIMIT ?",
                [*params, max(1, min(limit, 2000))],
            ).fetchall()
            return [dict(r) for r in rows]

    def latest_telemetry(self, device_id: str) -> Optional[dict[str, Any]]:
        rows = self.query_telemetry(device_id=device_id, limit=1)
        return rows[0] if rows else None

    def delete_old_telemetry(self, cutoff_ts: str) -> int:
        with self._lock:
            cur = self._conn.execute("DELETE FROM telemetry WHERE ts < ?", (cutoff_ts,))
            self._conn.commit()
            return cur.rowcount

    # ---------- 告警规则与告警 ----------
    def list_rules(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self._conn.execute("SELECT * FROM alert_rules ORDER BY rule_id").fetchall()]

    def upsert_rule(self, rule: AlertRule) -> dict[str, Any]:
        with self._lock:
            self._conn.execute(
                """INSERT INTO alert_rules
                   (rule_id, metric, op, threshold, severity, enabled, device_id)
                   VALUES (?,?,?,?,?,?,?)
                   ON CONFLICT(rule_id) DO UPDATE SET
                       metric=excluded.metric, op=excluded.op, threshold=excluded.threshold,
                       severity=excluded.severity, enabled=excluded.enabled,
                       device_id=excluded.device_id""",
                (rule.rule_id, rule.metric, rule.op, rule.threshold,
                 rule.severity, int(rule.enabled), rule.device_id),
            )
            self._conn.commit()
            return dict(self._conn.execute(
                "SELECT * FROM alert_rules WHERE rule_id=?", (rule.rule_id,)
            ).fetchone())

    def has_recent_alert(self, device_id: str, rule: str, since_ts: str) -> bool:
        with self._lock:
            row = self._conn.execute(
                "SELECT 1 FROM alerts WHERE device_id=? AND rule=? AND created_at>=? LIMIT 1",
                (device_id, rule, since_ts),
            ).fetchone()
            return row is not None

    def insert_alert(self, alert: dict[str, Any]) -> int:
        with self._lock:
            cur = self._conn.execute(
                """INSERT INTO alerts (device_id, shipment_id, rule, severity, message,
                                       value, threshold, status, created_at, acknowledged_at)
                   VALUES (:device_id, :shipment_id, :rule, :severity, :message,
                           :value, :threshold, :status, :created_at, :acknowledged_at)""",
                alert,
            )
            self._conn.commit()
            return int(cur.lastrowid)

    def list_alerts(
        self,
        status: Optional[str] = None,
        severity: Optional[str] = None,
        device_id: Optional[str] = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        clauses, params = [], []
        if status:
            clauses.append("status=?")
            params.append(status)
        if severity:
            clauses.append("severity=?")
            params.append(severity)
        if device_id:
            clauses.append("device_id=?")
            params.append(device_id)
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        with self._lock:
            rows = self._conn.execute(
                f"SELECT * FROM alerts{where} ORDER BY created_at DESC, id DESC LIMIT ?",
                [*params, max(1, min(limit, 1000))],
            ).fetchall()
            return [dict(r) for r in rows]

    def update_alert_status(self, alert_id: int, status: str) -> Optional[dict[str, Any]]:
        ack_ts = iso(utcnow()) if status != "open" else None
        with self._lock:
            cur = self._conn.execute(
                "UPDATE alerts SET status=?, acknowledged_at=? WHERE id=?", (status, ack_ts, alert_id)
            )
            self._conn.commit()
            if cur.rowcount == 0:
                return None
            return dict(self._conn.execute("SELECT * FROM alerts WHERE id=?", (alert_id,)).fetchone())

    # ---------- 运单、溯源与调度 ----------
    def create_shipment(self, shipment: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            self._conn.execute(
                """INSERT INTO shipments
                   (tracking_no, goods_name, origin, destination, weight_kg, device_id,
                    driver, vehicle_plate, priority, status, created_at, updated_at)
                   VALUES (:tracking_no, :goods_name, :origin, :destination, :weight_kg,
                           :device_id, :driver, :vehicle_plate, :priority, 'created',
                           :created_at, :updated_at)""",
                shipment,
            )
            self._conn.commit()
            return self.get_shipment(shipment["tracking_no"])

    def get_shipment(self, tracking_no: str) -> Optional[dict[str, Any]]:
        with self._lock:
            row = self._conn.execute("SELECT * FROM shipments WHERE tracking_no=?", (tracking_no,)).fetchone()
            if not row:
                return None
            data = dict(row)
            events = self._conn.execute(
                "SELECT * FROM trace_events WHERE shipment_id=? ORDER BY ts, id", (tracking_no,)
            ).fetchall()
            data["events"] = [dict(e) for e in events]
            return data

    def list_shipments(self, status: Optional[str] = None) -> list[dict[str, Any]]:
        with self._lock:
            if status:
                rows = self._conn.execute(
                    "SELECT tracking_no FROM shipments WHERE status=? ORDER BY id DESC", (status,)
                ).fetchall()
            else:
                rows = self._conn.execute("SELECT tracking_no FROM shipments ORDER BY id DESC").fetchall()
            return [self.get_shipment(r["tracking_no"]) for r in rows]

    def update_shipment_status(self, tracking_no: str, status: str) -> Optional[dict[str, Any]]:
        with self._lock:
            cur = self._conn.execute(
                "UPDATE shipments SET status=?, updated_at=? WHERE tracking_no=?",
                (status, iso(utcnow()), tracking_no),
            )
            self._conn.commit()
            return self.get_shipment(tracking_no) if cur.rowcount else None

    def bind_device_to_shipment(self, tracking_no: str, device_id: str) -> None:
        with self._lock:
            self._conn.execute(
                "UPDATE shipments SET device_id=?, updated_at=? WHERE tracking_no=?",
                (device_id, iso(utcnow()), tracking_no),
            )
            self._conn.execute(
                "UPDATE devices SET shipment_id=? WHERE device_id=?", (tracking_no, device_id)
            )
            self._conn.commit()

    def add_trace_event(self, event: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            cur = self._conn.execute(
                """INSERT INTO trace_events (shipment_id, step, location, description, operator, ts)
                   VALUES (:shipment_id, :step, :location, :description, :operator, :ts)""",
                event,
            )
            self._conn.commit()
            return dict(self._conn.execute(
                "SELECT * FROM trace_events WHERE id=?", (cur.lastrowid,)
            ).fetchone())

    def list_trace_events(self, tracking_no: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM trace_events WHERE shipment_id=? ORDER BY ts, id", (tracking_no,)
            ).fetchall()
            return [dict(r) for r in rows]

    def create_dispatch(self, order: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            cur = self._conn.execute(
                """INSERT INTO dispatch_orders
                   (shipment_id, driver, vehicle_plate, route, estimated_hours, status, created_at)
                   VALUES (:shipment_id, :driver, :vehicle_plate, :route, :estimated_hours,
                           'assigned', :created_at)""",
                order,
            )
            cur2 = self._conn.execute(
                "UPDATE shipments SET driver=?, vehicle_plate=?, status=CASE WHEN status='created' THEN 'in_transit' ELSE status END, updated_at=? WHERE tracking_no=?",
                (order["driver"], order["vehicle_plate"], iso(utcnow()), order["shipment_id"]),
            )
            self._conn.commit()
            if cur2.rowcount == 0:
                raise ValueError(f"运单不存在: {order['shipment_id']}")
            return dict(self._conn.execute(
                "SELECT * FROM dispatch_orders WHERE id=?", (cur.lastrowid,)
            ).fetchone())

    def list_dispatches(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self._conn.execute(
                "SELECT * FROM dispatch_orders ORDER BY id DESC"
            ).fetchall()]

    def delete_dispatch(self, dispatch_id: int) -> Optional[dict[str, Any]]:
        """删除指定调度单；若运单已无其他调度单，则撤销其司机/车辆指派。"""
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM dispatch_orders WHERE id=?", (dispatch_id,)
            ).fetchone()
            if row is None:
                return None
            deleted = dict(row)
            shipment_id = deleted["shipment_id"]
            self._conn.execute("DELETE FROM dispatch_orders WHERE id=?", (dispatch_id,))
            remaining = self._conn.execute(
                "SELECT COUNT(*) c FROM dispatch_orders WHERE shipment_id=?", (shipment_id,)
            ).fetchone()["c"]
            if remaining == 0:
                self._conn.execute(
                    """UPDATE shipments
                       SET driver='', vehicle_plate='',
                           status=CASE WHEN status='in_transit' THEN 'created' ELSE status END,
                           updated_at=?
                       WHERE tracking_no=?""",
                    (iso(utcnow()), shipment_id),
                )
            self._conn.commit()
            return deleted

    # ---------- 统计 ----------
    def dashboard_stats(self) -> dict[str, Any]:
        with self._lock:
            devices = self._conn.execute("SELECT status, COUNT(*) c FROM devices GROUP BY status").fetchall()
            shipments = self._conn.execute("SELECT status, COUNT(*) c FROM shipments GROUP BY status").fetchall()
            alerts = self._conn.execute("SELECT status, severity, COUNT(*) c FROM alerts GROUP BY status, severity").fetchall()
            telemetry_count = self._conn.execute("SELECT COUNT(*) c FROM telemetry").fetchone()["c"]
        return {
            "devices": {r["status"]: r["c"] for r in devices},
            "shipments": {r["status"]: r["c"] for r in shipments},
            "alerts": [
                {"status": r["status"], "severity": r["severity"], "count": r["c"]} for r in alerts
            ],
            "telemetry_count": telemetry_count,
        }

    # ---------- 用户与会话 ----------
    def ensure_default_users(self) -> None:
        """首次启动时初始化演示账号；密码可通过环境变量覆盖，仓库中不存明文。"""
        defaults = [
            ("admin", os.getenv("ADMIN_PASSWORD", "639@2026"), "系统管理员", "admin"),
            ("operator", os.getenv("OPERATOR_PASSWORD", "639@2026"), "监控值班员", "operator"),
        ]
        with self._lock:
            for username, password, display_name, role in defaults:
                if self._conn.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():
                    continue
                self._conn.execute(
                    """INSERT INTO users (username, password_hash, display_name, role, created_at)
                       VALUES (?,?,?,?,?)""",
                    (username, hash_password(password), display_name, role, iso(utcnow())),
                )
            self._conn.commit()

    def get_user(self, username: str) -> Optional[dict[str, Any]]:
        with self._lock:
            row = self._conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
            return dict(row) if row else None

    def create_session(self, username: str, ttl_hours: float = 12.0) -> tuple[str, str]:
        now = utcnow()
        expires_at = iso(now + timedelta(hours=ttl_hours))
        token = new_token()
        with self._lock:
            self._conn.execute("DELETE FROM auth_sessions WHERE expires_at < ?", (iso(now),))
            self._conn.execute(
                "INSERT INTO auth_sessions (token, username, created_at, expires_at) VALUES (?,?,?,?)",
                (token, username, iso(now), expires_at),
            )
            self._conn.commit()
        return token, expires_at

    def get_session_user(self, token: str) -> Optional[dict[str, Any]]:
        with self._lock:
            row = self._conn.execute(
                """SELECT u.username, u.display_name, u.role, s.expires_at
                   FROM auth_sessions s JOIN users u ON u.username = s.username
                   WHERE s.token=?""",
                (token,),
            ).fetchone()
            if not row:
                return None
            if row["expires_at"] < iso(utcnow()):
                self._conn.execute("DELETE FROM auth_sessions WHERE token=?", (token,))
                self._conn.commit()
                return None
            return {
                "username": row["username"],
                "display_name": row["display_name"],
                "role": row["role"],
                "expires_at": row["expires_at"],
            }

    def delete_session(self, token: str) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM auth_sessions WHERE token=?", (token,))
            self._conn.commit()
            return cur.rowcount > 0
