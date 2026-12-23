# REST API 文档

基础路径：`http://127.0.0.1:8000`；交互式 Swagger 文档：`/docs`，OpenAPI JSON：`/openapi.json`。

## 登录认证 `/api/auth`

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/auth/login` | 账号密码登录，签发会话令牌；`remember=true` 时有效期 7 天，否则 `AUTH_TOKEN_HOURS`（默认 12 小时） |
| GET | `/api/auth/me` | 携带 `Authorization: Bearer <token>` 查询当前用户 |
| POST | `/api/auth/logout` | 注销当前令牌 |

登录请求体：

```json
{"username":"admin","password":"639@2026","remember":false}
```

登录响应：

```json
{"token":"<随机令牌>","expires_at":"2026-12-23T16:00:00+00:00","user":{"username":"admin","display_name":"系统管理员","role":"admin"}}
```

页面入口：`/login` 为登录页，`/` 为监控大屏（未登录时前端自动跳转登录页）。设置 `AUTH_REQUIRED=true` 后，所有 `/api/*`（`/api/auth/*` 除外）均需 Bearer 令牌。

## 看板与健康检查

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/health` | 健康检查、版本与服务器时间 |
| GET | `/api/dashboard` | 总览 KPI、设备最新遥测、未处理告警、最近运单、接入模式 |

## 设备管理 `/api/devices`

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/devices?status=&warehouse=` | 设备列表，支持按状态/仓库筛选 |
| POST | `/api/devices` | 登记或更新设备 |
| GET | `/api/devices/{device_id}` | 设备详情 |
| GET | `/api/devices/{device_id}/telemetry?limit=50` | 最新遥测与历史 |
| POST | `/api/devices/{device_id}/command` | 下发指令（`set_report_interval`/`set_threshold`/`reboot`/`locate`/`buzzer`） |
| DELETE | `/api/devices/{device_id}` | 删除设备 |

登记设备请求体：

```json
{"device_id":"ESP32-WH01-A01","name":"A区冷链温湿度终端","device_type":"ESP32","warehouse":"A区智慧仓","shipment_id":"SF63920260001","firmware":"2.3.0"}
```

## 遥测数据 `/api/telemetry`

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/telemetry?device_id=&start=&end=&limit=100` | 查询历史遥测（ISO8601 时间过滤） |
| GET | `/api/telemetry/stats?device_id=&limit=500` | 各数值指标 min/max/avg 聚合 |
| POST | `/api/telemetry` | HTTP 上报遥测（兼容无 MQTT 环境，会触发同样的预警链路） |

上报请求体：

```json
{"device_id":"ESP32-WH01-A01","temperature":4.6,"humidity":56.2,"battery":92.0,"vibration":0.18,"light":320.0,"rssi":-65,"cargo_status":"normal","source":"simulator"}
```

## 异常预警 `/api/alerts`

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/alerts?status=&severity=&device_id=&limit=100` | 告警列表 |
| POST | `/api/alerts/{alert_id}/ack` | 确认或关闭告警：`{"status":"acknowledged"}` |
| GET | `/api/alerts/rules` | 查询预警规则 |
| PUT | `/api/alerts/rules/{rule_id}` | 修改规则阈值/启用状态 |

## 运单、溯源与调度

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/shipments?status=` | 运单列表（含溯源链） |
| POST | `/api/shipments` | 创建运单并自动生成「入库」溯源事件 |
| GET | `/api/shipments/{tracking_no}` | 运单详情 |
| PATCH | `/api/shipments/{tracking_no}/status` | 更新状态 `created/in_transit/delivered/exception` |
| POST | `/api/shipments/{tracking_no}/events` | 追加溯源事件 |
| GET | `/api/shipments/{tracking_no}/trace` | 查询完整溯源时间线 |
| GET | `/api/dispatch` | 调度单列表 |
| POST | `/api/dispatch` | 创建调度单并指派司机、车辆、路线 |
| DELETE | `/api/dispatch/{dispatch_id}` | **仅管理员**（需 `Authorization: Bearer <admin_token>`，值班员返回 403）删除指定调度单；若运单无其他调度单，则清空司机/车辆指派并将 `in_transit` 回退为 `created` |

创建运单示例：

```json
{"tracking_no":"SF63920269999","goods_name":"生鲜冷链-蓝莓","origin":"北京新发地仓","destination":"北京朝阳配送站","weight_kg":120.5,"device_id":"ESP32-WH01-A01","priority":"cold_chain"}
```
