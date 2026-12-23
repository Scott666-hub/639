"""预警与规则管理接口。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request

from ..models import AlertAck, AlertRule

router = APIRouter(prefix="/api/alerts", tags=["异常预警"])


@router.get("", summary="告警列表")
def list_alerts(
    request: Request,
    status: str | None = Query(None, pattern="^(open|acknowledged|resolved)$"),
    severity: str | None = Query(None, pattern="^(info|warning|critical)$"),
    device_id: str | None = None,
    limit: int = Query(100, ge=1, le=1000),
):
    return request.app.state.db.list_alerts(status=status, severity=severity, device_id=device_id, limit=limit)


@router.post("/{alert_id}/ack", summary="确认或关闭告警")
def ack_alert(request: Request, alert_id: int, body: AlertAck):
    result = request.app.state.db.update_alert_status(alert_id, body.status)
    if not result:
        raise HTTPException(404, f"告警不存在: {alert_id}")
    return result


@router.get("/rules", summary="预警规则列表")
def list_rules(request: Request):
    return request.app.state.db.list_rules()


@router.put("/rules/{rule_id}", summary="更新预警规则阈值")
def upsert_rule(request: Request, rule_id: str, body: AlertRule):
    if body.rule_id != rule_id:
        raise HTTPException(400, "路径中的 rule_id 与请求体不一致")
    return request.app.state.db.upsert_rule(body)
