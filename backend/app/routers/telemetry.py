"""遥测数据查询与上报接口。"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from ..models import TelemetryIngest

router = APIRouter(prefix="/api/telemetry", tags=["遥测数据"])

NUMERIC_METRICS = ("temperature", "humidity", "battery", "vibration", "light")


@router.get("", summary="查询历史遥测")
def query_telemetry(
    request: Request,
    device_id: str | None = None,
    start: str | None = None,
    end: str | None = None,
    limit: int = Query(100, ge=1, le=2000),
):
    return request.app.state.db.query_telemetry(device_id=device_id, start=start, end=end, limit=limit)


@router.post("", status_code=201, summary="HTTP 上报遥测（兼容无 MQTT 环境）")
def ingest_telemetry(request: Request, body: TelemetryIngest):
    return request.app.state.pipeline.ingest(body)


@router.get("/stats", summary="遥测统计聚合")
def telemetry_stats(
    request: Request,
    device_id: str | None = None,
    start: str | None = None,
    end: str | None = None,
    limit: int = Query(500, ge=1, le=2000),
):
    rows = request.app.state.db.query_telemetry(device_id=device_id, start=start, end=end, limit=limit)
    result = {"count": len(rows), "metrics": {}}
    for metric in NUMERIC_METRICS:
        values = [float(r[metric]) for r in rows if r.get(metric) is not None]
        if values:
            result["metrics"][metric] = {
                "min": round(min(values), 2),
                "max": round(max(values), 2),
                "avg": round(sum(values) / len(values), 2),
            }
    return result
