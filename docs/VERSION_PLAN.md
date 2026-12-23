# 版本规划与归档（v1.0 / v2.0 / v3.0）

依据团队源代码管理制度，项目分三个阶段迭代，每个阶段在 `main` 分支打版本标签并留存归档，配套文档与环境说明一并保存。

| 版本 | 阶段主题 | 主要交付 | 对应目录/能力 |
| --- | --- | --- | --- |
| `v1.0` | 感知与接入原型 | 分层物联网架构、RT-Thread 感知节点、MQTT 协议、FastAPI 设备/遥测接入与 SQLite 时序存储 | `embedded/`, `backend/app/{config,models,database,mqtt_gateway,pipeline}.py`, `docs/ARCHITECTURE.md`, `docs/MQTT_PROTOCOL.md` |
| `v2.0` | 预警与可视化 | 阈值预警引擎、离线扫描、告警确认闭环、中文可视化监控大屏、设备模拟器 | `backend/app/{alert_engine,timeseries}.py`, `web/`, `embedded/simulator/`, `docs/API.md` |
| `v3.0` | 溯源调度与完整交付 | 运单追踪与全程溯源链、调度看板、演示数据、Docker Compose、自动化测试与 CI、完整团队文档 | `backend/app/routers/shipments.py`, `backend/app/seed.py`, `backend/tests/`, `.github/workflows/ci.yml`, `docs/TEAM.md`, `docs/DEPLOYMENT.md` |

## 复现方式

```bash
git clone https://github.com/Scott666-hub/639.git
cd 639
git checkout v3.0            # 或 v1.0 / v2.0 查看对应阶段归档
python -m pip install -r requirements.txt
uvicorn backend.app.main:app --port 8000
pytest -q
```

## 提交与合并规范

1. 从 `develop` 创建 `feature/<模块名>` 或 `hotfix/<问题>` 分支。
2. 开发完成后自测（至少 `pytest -q` 通过），提交信息写明 `feat/fix/docs/test: 变更说明`。
3. 发起 PR 由负责人审核，合并回 `develop`；阶段验收后合并至 `main` 并打标签。
