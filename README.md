# Team 639 · 智慧物流监测调度系统

> 团队宣言：同心聚力，智创未来。｜中文寓意：一步一步前进

面向中小物流场景的低成本物联网监测与调度管理系统：利用 STM32 / ESP32 感知设备采集货物环境与位置信息，经 MQTT 传输，由 FastAPI 后端完成接入、时序存储、异常预警、全程溯源与调度管理，并通过可视化监控大屏实时呈现。

## 分层架构

| 层级 | 技术选型 | 对应目录 |
| --- | --- | --- |
| 感知层 | STM32、ESP32（温湿度/震动/光照/电量/GPS） | `embedded/esp32_rtthread/`, `embedded/stm32_rtthread/` |
| 嵌入式 OS | RT-Thread（多线程采集 + 看门狗） | `embedded/*/rtconfig.h` |
| 通信层 | MQTT（EMQX / Mosquitto，支持本地内存总线降级） | `backend/app/mqtt_gateway.py` |
| 平台层 | ThingsBoard 兼容载荷 / 公有云 IoT 接入（可选 InfluxDB 2.x） | `backend/app/timeseries.py` |
| 应用层 | FastAPI + SQLite 时序表 + 预警引擎 + 溯源调度 | `backend/app/` |
| 展示层 | 零外部依赖中文可视化监控大屏 | `web/` |

## 核心功能

- **设备接入**：即插即用自动建档、在线/离线状态监控、控制指令下发
- **状态监测**：温度、湿度、震动、电量、光照、定位及 RSSI 时序采集与曲线展示
- **异常预警**：可配置阈值规则（超温/高湿/冲击/低电量/离线）+ 冷却去重 + 确认闭环
- **全程溯源**：运单全生命周期事件链（入库→出库→装车→中转→配送→签收）
- **调度管理**：司机、车辆、路线指派与调度单看板
- **低成本可复现**：无外部服务即可 `uvicorn` 启动；接入 EMQX/InfluxDB 后可直接用于联调与部署

## 快速开始

```bash
# 1. 安装依赖
python -m pip install -r requirements.txt

# 2. 启动服务（自动填充演示数据，首次启动监听 8000 端口）
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000

# 3. 浏览器打开登录页（登录后自动进入监控大屏）
# http://127.0.0.1:8000/login
# API 文档: http://127.0.0.1:8000/docs

# 4. 另开终端运行设备模拟器，观察实时数据与告警
python embedded/simulator/device_simulator.py --mode http --interval 2 --anomaly
```

演示账号（可在 `.env` 中用 `ADMIN_PASSWORD` / `OPERATOR_PASSWORD` 覆盖，生产环境请务必修改）：

| 用户名 | 密码 | 角色 |
| --- | --- | --- |
| `admin` | `639@2026` | 系统管理员 |
| `operator` | `639@2026` | 监控值班员 |

密码以 PBKDF2-HMAC-SHA256 加盐哈希存入 SQLite，登录签发随机会话令牌（`Authorization: Bearer <token>`），支持「记住我」与退出登录。默认仅前端启用登录门禁，如需让所有业务 API 也强制鉴权，设置环境变量 `AUTH_REQUIRED=true`。

使用 Docker 一键启动 EMQX + 后端：

```bash
docker compose up -d --build
```

运行测试：

```bash
pytest -q
```

## 分支与版本

- `main`：稳定发布版；`develop`：开发集成分支；`feature/*`：功能分支；`hotfix/*`：修复分支
- 版本标签：`v1.0`（感知与接入原型）、`v2.0`（预警与可视化）、`v3.0`（溯源调度与完整交付）
- 详见 [docs/VERSION_PLAN.md](docs/VERSION_PLAN.md) 与 [docs/TEAM.md](docs/TEAM.md)

## 文档索引

- [系统架构设计](docs/ARCHITECTURE.md)
- [REST API 文档](docs/API.md)
- [MQTT 通信协议](docs/MQTT_PROTOCOL.md)
- [部署与环境说明](docs/DEPLOYMENT.md)
- [团队与管理制度](docs/TEAM.md)
- [版本规划与归档](docs/VERSION_PLAN.md)

## 团队成员（639 团队）

| 姓名 | 学号 | 角色 |
| --- | --- | --- |
| 张伯涵 | 2023984130828 | 项目经理 Master |
| 张京阳 | 2023984130829 | 技术主管 |
| 信润泽 | 2023984130824 | Team 成员 |
| 许庆基 | 2023984130825 | PO 产品经理 |

© 2026 Team 639 · MIT License
