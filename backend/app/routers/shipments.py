"""运单追踪、全程溯源与调度管理接口。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from ..models import DispatchCreate, ShipmentCreate, TraceEventIn, iso, utcnow
from .auth import require_admin

router = APIRouter(tags=["运单与调度"])


class StatusUpdate(BaseModel):
    status: str


@router.get("/api/shipments", summary="运单列表")
def list_shipments(request: Request, status: str | None = None):
    return request.app.state.db.list_shipments(status=status)


@router.post("/api/shipments", status_code=201, summary="创建运单并生成首条溯源记录")
def create_shipment(request: Request, body: ShipmentCreate):
    db = request.app.state.db
    now = iso(utcnow())
    data = body.model_dump()
    data.update({"created_at": now, "updated_at": now})
    try:
        shipment = db.create_shipment(data)
    except Exception as exc:
        if "UNIQUE" in str(exc):
            raise HTTPException(409, f"运单号已存在: {body.tracking_no}")
        raise
    db.add_trace_event({
        "shipment_id": shipment["tracking_no"],
        "step": "入库",
        "location": body.origin,
        "description": f"货物 {body.goods_name} 入库登记，重量 {body.weight_kg} kg",
        "operator": "仓储管理员",
        "ts": now,
    })
    if body.device_id:
        db.bind_device_to_shipment(body.tracking_no, body.device_id)
    return db.get_shipment(body.tracking_no)


@router.get("/api/shipments/{tracking_no}", summary="运单详情（含溯源链）")
def get_shipment(request: Request, tracking_no: str):
    shipment = request.app.state.db.get_shipment(tracking_no)
    if not shipment:
        raise HTTPException(404, f"运单不存在: {tracking_no}")
    return shipment


@router.patch("/api/shipments/{tracking_no}/status", summary="更新运单状态")
def update_shipment_status(request: Request, tracking_no: str, body: StatusUpdate):
    if body.status not in {"created", "in_transit", "delivered", "exception"}:
        raise HTTPException(400, "非法运单状态")
    result = request.app.state.db.update_shipment_status(tracking_no, body.status)
    if not result:
        raise HTTPException(404, f"运单不存在: {tracking_no}")
    return result


@router.post("/api/shipments/{tracking_no}/events", status_code=201, summary="追加溯源事件")
def add_trace_event(request: Request, tracking_no: str, body: TraceEventIn):
    db = request.app.state.db
    if not db.get_shipment(tracking_no):
        raise HTTPException(404, f"运单不存在: {tracking_no}")
    return db.add_trace_event({
        "shipment_id": tracking_no,
        "step": body.step,
        "location": body.location,
        "description": body.description,
        "operator": body.operator,
        "ts": iso(utcnow()),
    })


@router.get("/api/shipments/{tracking_no}/trace", summary="查询完整溯源链")
def get_trace(request: Request, tracking_no: str):
    db = request.app.state.db
    if not db.get_shipment(tracking_no):
        raise HTTPException(404, f"运单不存在: {tracking_no}")
    return {"tracking_no": tracking_no, "events": db.list_trace_events(tracking_no)}


@router.get("/api/dispatch", summary="调度单列表")
def list_dispatch(request: Request):
    return request.app.state.db.list_dispatches()


@router.post("/api/dispatch", status_code=201, summary="创建调度单并指派司机车辆")
def create_dispatch(request: Request, body: DispatchCreate):
    try:
        return request.app.state.db.create_dispatch({
            **body.model_dump(),
            "created_at": iso(utcnow()),
        })
    except ValueError as exc:
        raise HTTPException(404, str(exc))


@router.delete("/api/dispatch/{dispatch_id}", summary="删除指定调度单（仅管理员）")
def delete_dispatch(request: Request, dispatch_id: int, _admin: dict = Depends(require_admin)):
    deleted = request.app.state.db.delete_dispatch(dispatch_id)
    if deleted is None:
        raise HTTPException(404, f"调度单不存在: {dispatch_id}")
    return {
        "deleted": deleted,
        "message": f"已删除调度单 #{dispatch_id}（{deleted['shipment_id']}）",
    }
