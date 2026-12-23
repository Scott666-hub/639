# 系统架构设计

## 1. 设计目标

面向中小物流场景，以低成本硬件与开源组件实现「货物全程追踪、状态监测、异常预警」，并保证本地零依赖可运行、云端可平滑扩展。

## 2. 分层架构

```
┌──────────────────────────────────────────────────────────────┐
│ 展示层   Web 监控大屏（KPI / 设备列表 / 趋势曲线 / 告警 / 溯源 / 调度） │
├──────────────────────────────────────────────────────────────┤
│ 应用层   FastAPI REST API  ─  预警引擎  ─  运单溯源与调度服务        │
├──────────────────────────────────────────────────────────────┤
│ 数据层   SQLite 时序表（默认）  │  可选 InfluxDB 2.x 时序库          │
├──────────────────────────────────────────────────────────────┤
│ 接入层   MQTT Gateway (paho-mqtt) / 进程内 MemoryBroker / HTTP 上报  │
│          EMQX / ThingsBoard / 公有云 IoT 平台                     │
├──────────────────────────────────────────────────────────────┤
│ 感知层   ESP32 (WiFi) + STM32 (RS485/AT)  running RT-Thread       │
│          BME280/DHT22 · MPU6050/震动 · BH1750 · GPS · 电池 ADC     │
└──────────────────────────────────────────────────────────────┘
```

## 3. 数据流

1. 感知节点在 RT-Thread 线程中周期采集传感器，封装为统一 JSON 帧。
2. 经 MQTT 发布到 `639/v1/devices/{device_id}/telemetry`（无 Broker 时由模拟器直连 HTTP `/api/telemetry`）。
3. `MqttGateway.handle_message()` 校验主题与设备 ID，送入 `TelemetryPipeline.ingest()`。
4. 管道按序完成：自动设备建档 → 遥测落库（SQLite，可选 InfluxDB）→ 更新在线状态 → 触发 `AlertEngine.evaluate()`。
5. 后台任务每 30 秒执行 `scan_offline_devices()`，对超时未上报设备生成离线告警。
6. 监控大屏每 5 秒轮询 `/api/dashboard` 等接口，实时刷新设备、曲线、告警与运单。

## 4. 关键模块

| 模块 | 文件 | 职责 |
| --- | --- | --- |
| 配置 | `backend/app/config.py` | 环境变量注入，密钥不落仓库 |
| 数据访问 | `backend/app/database.py` | 线程安全 SQLite，含 7 张表与时序索引 |
| 时序适配 | `backend/app/timeseries.py` | InfluxDB 2.x Line Protocol 可选写入 |
| 遥测管道 | `backend/app/pipeline.py` | 统一接入、落库、告警评估 |
| MQTT 网关 | `backend/app/mqtt_gateway.py` | 主题解析、外部 Broker 与内存总线切换、指令下发 |
| 预警引擎 | `backend/app/alert_engine.py` | 规则评估、冷却去重、离线扫描 |
| 业务路由 | `backend/app/routers/` | 设备/遥测/告警/运单/调度/看板 REST API |

## 5. 告警规则

| 规则 ID | 指标 | 条件 | 默认级别 |
| --- | --- | --- | --- |
| `temp_high` | 温度 | > 45 °C | critical |
| `temp_low` | 温度 | < -10 °C | warning |
| `humidity_high` | 湿度 | > 90 %RH | warning |
| `humidity_low` | 湿度 | < 10 %RH | info |
| `vibration_shock` | 震动 | > 3.0 g | critical |
| `battery_low` | 电量 | < 15 % | warning |
| `device_offline` | 离线时长 | > 300 s | warning |

规则可通过 `/api/alerts/rules/{rule_id}` 在线调整；同一设备同一规则在冷却期（默认 180 秒）内只触发一次。

## 6. 扩展路径

- 接入 ThingsBoard：将载荷与其 telemetry topic 对齐后可直连，或将 MQTT 桥接至 EMQX。
- 切换专业时序库：配置 `INFLUXDB_URL/TOKEN/ORG/BUCKET` 即同步写入 InfluxDB 2.x，SQLite 仍作为业务与缓存底座。
- 规模化部署：API 无状态，可多实例运行；Broker 与 InfluxDB 独立扩容。
