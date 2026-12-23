# Team 639 · 智慧物流监测调度系统（v1.0 感知与接入原型）

> 团队宣言：同心聚力，智创未来。｜中文寓意：一步一步前进

本版本完成分层物联网架构的感知与接入原型：ESP32/STM32 + RT-Thread 采集货物环境数据，通过 MQTT（或本地内存总线/HTTP）上报，FastAPI 后端完成设备建档、遥测时序存储与基础查询。

## 目录

- `embedded/esp32_rtthread/`、`embedded/stm32_rtthread/`：RT-Thread 感知节点源码
- `backend/app/`：FastAPI 接入层、MQTT 网关、SQLite 时序存储
- `docs/ARCHITECTURE.md`、`docs/MQTT_PROTOCOL.md`、`docs/DEPLOYMENT.md`

## 快速开始

```bash
python -m pip install -r requirements.txt
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
# http://127.0.0.1:8000/docs
```

版本规划见 `docs/VERSION_PLAN.md`（v1.0 / v2.0 / v3.0）。
