# MQTT 通信协议（v1）

## 主题规范

前缀默认 `639/v1`，可通过 `MQTT_TOPIC_PREFIX` 调整。

| 方向 | 主题 | QoS | 说明 |
| --- | --- | --- | --- |
| 设备 → 平台 | `639/v1/devices/{device_id}/telemetry` | 1 | 遥测数据上报 |
| 平台 → 设备 | `639/v1/devices/{device_id}/command` | 1 | 控制指令下发 |
| 设备 → 平台 | `639/v1/devices/{device_id}/status` | 1 | 上下线状态（预留） |

`device_id` 允许字符：`[A-Za-z0-9_-]+`。平台以上报主题中的 `device_id` 为准，忽略载荷中伪造的同名字段。

## 遥测载荷（JSON）

```json
{
  "device_id": "ESP32-WH01-A01",
  "ts": "2026-12-21T10:00:00+00:00",
  "temperature": 4.6,
  "humidity": 56.2,
  "latitude": 39.9042,
  "longitude": 116.4074,
  "battery": 92.0,
  "vibration": 0.18,
  "light": 320.0,
  "rssi": -65,
  "cargo_status": "normal",
  "source": "mqtt"
}
```

| 字段 | 类型 | 范围 | 必填 | 说明 |
| --- | --- | --- | --- | --- |
| `device_id` | string | 2-64 | 否（主题提供） | 设备唯一编号 |
| `ts` | ISO8601 | — | 否 | 默认取平台接收时间 |
| `temperature` | float | -80 ~ 150 | 否 | 摄氏度 |
| `humidity` | float | 0 ~ 100 | 否 | 相对湿度 %RH |
| `latitude` / `longitude` | float | ±90 / ±180 | 否 | GPS 坐标 |
| `battery` | float | 0 ~ 100 | 否 | 电量百分比 |
| `vibration` | float | 0 ~ 50 | 否 | 震动加速度 g |
| `light` | float | ≥ 0 | 否 | 光照 lux |
| `rssi` | int | -120 ~ 0 | 否 | 无线信号强度 dBm |
| `cargo_status` | enum | normal/moving/shock/open/unknown | 否 | 货物状态 |

## 控制指令载荷

```json
{"command": "set_report_interval", "params": {"seconds": 60}}
```

支持的 `command`：`set_report_interval`、`set_threshold`、`reboot`、`locate`、`buzzer`。

## 与 ThingsBoard / 公有云 IoT 的兼容

- 载荷为纯 JSON 键值对象，可直接映射为 ThingsBoard 遥测属性（timeseries）。
- 更换 Broker 只需设置 `MQTT_ENABLED=true`、`MQTT_BROKER_HOST/PORT`、`MQTT_USERNAME/PASSWORD`。
- 不配置外部 Broker 时，系统自动使用进程内 `MemoryBroker`，模拟器可通过 HTTP `/api/telemetry` 完成同链路联调。
