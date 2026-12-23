# Team 639 · 智慧物流监测调度系统（v2.0 预警与可视化）

> 团队宣言：同心聚力，智创未来。｜中文寓意：一步一步前进

本版本在 v1.0 感知接入基础上新增：阈值预警引擎与离线扫描、告警确认闭环、中文可视化监控大屏、设备模拟器，以及可选 InfluxDB 2.x 时序写入。

## 目录

- `backend/app/alert_engine.py`、`backend/app/timeseries.py`：异常预警与时序扩展
- `web/`：设备监控、趋势曲线、告警中心可视化大屏
- `embedded/simulator/`：HTTP / MQTT 设备模拟器
- `docs/API.md`：REST API 文档

## 快速开始

```bash
python -m pip install -r requirements.txt
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
# 大屏: http://127.0.0.1:8000/
python embedded/simulator/device_simulator.py --mode http --anomaly
```

版本规划见 `docs/VERSION_PLAN.md`（v1.0 / v2.0 / v3.0）。
