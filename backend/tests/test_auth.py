"""登录认证与会话接口测试。"""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import create_app


def test_login_success_and_me(client):
    resp = client.post("/api/auth/login", json={"username": "admin", "password": "639@2026"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["user"]["username"] == "admin"
    assert data["user"]["role"] == "admin"
    assert len(data["token"]) >= 32

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {data['token']}"})
    assert me.status_code == 200
    assert me.json()["display_name"] == "系统管理员"


def test_login_rejects_bad_credentials(client):
    assert client.post("/api/auth/login", json={"username": "admin", "password": "wrong"}).status_code == 401
    assert client.post("/api/auth/login", json={"username": "ghost", "password": "639@2026"}).status_code == 401
    assert client.get("/api/auth/me").status_code == 401


def test_logout_invalidates_token(client):
    token = client.post("/api/auth/login", json={"username": "operator", "password": "639@2026"}).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/auth/me", headers=headers).status_code == 200
    assert client.post("/api/auth/logout", headers=headers).json() == {"ok": True}
    assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_remember_me_extends_expiry(client):
    normal = client.post("/api/auth/login", json={"username": "admin", "password": "639@2026"}).json()
    remembered = client.post(
        "/api/auth/login", json={"username": "admin", "password": "639@2026", "remember": True}
    ).json()
    assert remembered["expires_at"] > normal["expires_at"]


def test_auth_required_mode(tmp_path):
    cfg = Settings(db_path=str(tmp_path / "strict.db"), auth_required=True)
    with TestClient(create_app(settings=cfg, seed_demo=False)) as c:
        assert c.get("/api/dashboard").status_code == 401
        assert c.post("/api/auth/login", json={"username": "admin", "password": "639@2026"}).status_code == 200
        token = c.post("/api/auth/login", json={"username": "admin", "password": "639@2026"}).json()["token"]
        assert c.get("/api/dashboard", headers={"Authorization": f"Bearer {token}"}).status_code == 200


def test_login_page_served(client):
    resp = client.get("/login")
    assert resp.status_code == 200
    assert "账号登录" in resp.text


def test_only_admin_can_delete_dispatch(client):
    """调度单删除权限：管理员允许，值班员 403，未登录 401。"""
    assert client.post("/api/shipments", json={
        "tracking_no": "SF639RBAC01", "goods_name": "权限测试货物", "origin": "深圳",
        "destination": "广州", "weight_kg": 2.0,
    }).status_code == 201
    disp = client.post("/api/dispatch", json={
        "shipment_id": "SF639RBAC01", "driver": "张师傅", "vehicle_plate": "粤B·RBAC01",
    })
    assert disp.status_code == 201
    dispatch_id = disp.json()["id"]

    admin_token = client.post(
        "/api/auth/login", json={"username": "admin", "password": "639@2026"}
    ).json()["token"]
    operator_token = client.post(
        "/api/auth/login", json={"username": "operator", "password": "639@2026"}
    ).json()["token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    operator_headers = {"Authorization": f"Bearer {operator_token}"}

    # 未登录与值班员均不可删除
    assert client.delete(f"/api/dispatch/{dispatch_id}").status_code == 401
    blocked = client.delete(f"/api/dispatch/{dispatch_id}", headers=operator_headers)
    assert blocked.status_code == 403
    assert "仅管理员" in blocked.json()["detail"]
    assert len(client.get("/api/dispatch").json()) == 1
    assert client.get("/api/shipments/SF639RBAC01").json()["status"] == "in_transit"

    # 管理员可以删除
    allowed = client.delete(f"/api/dispatch/{dispatch_id}", headers=admin_headers)
    assert allowed.status_code == 200
    assert client.get("/api/dispatch").json() == []
    assert client.get("/api/shipments/SF639RBAC01").json()["status"] == "created"
