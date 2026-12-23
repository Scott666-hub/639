# 部署与环境说明

## 1. 环境要求

| 组件 | 版本要求 | 说明 |
| --- | --- | --- |
| Python | ≥ 3.10 | 后端运行与测试 |
| RT-Thread | 4.1+ / 5.x | 嵌入式端，Studio 或 Env + SCons |
| EMQX / Mosquitto | MQTT 3.1.1 / 5.0 | 可选，生产联调推荐 EMQX 5.x |
| InfluxDB | 2.x | 可选，专业时序库 |
| Docker Compose | 2.x | 可选，一键编排 |

## 2. 本地零依赖运行

```bash
python -m pip install -r requirements.txt
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```

启动后自动在 `data/logistics.db` 建立 SQLite 数据库并填充演示数据（可通过 `SEED_DEMO=false` 关闭）。
访问 `http://127.0.0.1:8000/` 查看大屏，`http://127.0.0.1:8000/docs` 查看 API 文档。

## 3. 接入外部 MQTT Broker 与时序库

复制 `.env.example` 为 `.env` 并按需填写（`.env` 已被 `.gitignore` 忽略）：

```bash
cp .env.example .env
# 设置 MQTT_ENABLED=true, MQTT_BROKER_HOST=..., INFLUXDB_URL=..., INFLUXDB_TOKEN=...
```

或用 Docker Compose 一键启动 EMQX + API：

```bash
docker compose up -d --build
# EMQX 控制台: http://127.0.0.1:18083
```

## 4. 设备端烧录

- ESP32：见 `embedded/esp32_rtthread/README.md`
- STM32：见 `embedded/stm32_rtthread/README.md`
- 无硬件联调：`python embedded/simulator/device_simulator.py --mode http --anomaly`
  或 `--mode mqtt --broker <broker_host>`。

## 5. 运行测试

```bash
pytest -q
```

测试结果覆盖：设备/遥测/告警/运单/调度/看板 API、MQTT 主题解析与消息处理、预警规则与冷却去重、离线扫描。

## 6. 配置清单

完整环境变量见 `.env.example`。所有密钥（Wi-Fi 密码、MQTT 密码、InfluxDB Token）均通过环境变量或本地烧录配置提供，**严禁提交到仓库**。
