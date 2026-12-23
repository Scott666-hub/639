"""登录认证与会话管理接口。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from ..auth import verify_password

router = APIRouter(prefix="/api/auth", tags=["登录认证"])


class LoginIn(BaseModel):
    username: str
    password: str
    remember: bool = False


def extract_token(request: Request) -> str | None:
    """从 Authorization: Bearer <token> 中提取会话令牌。"""
    header = request.headers.get("Authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip() or None
    return None


def require_auth(request: Request) -> dict:
    """供强制鉴权模式使用的依赖：校验令牌并返回当前用户。"""
    token = extract_token(request)
    user = request.app.state.db.get_session_user(token) if token else None
    if not user:
        raise HTTPException(401, "登录已过期，请重新登录")
    return user


def require_admin(request: Request) -> dict:
    """仅管理员可执行的敏感操作：必须登录且角色为 admin。"""
    user = require_auth(request)
    if user.get("role") != "admin":
        raise HTTPException(403, "仅管理员有权执行此操作")
    return user


@router.post("/login", summary="账号密码登录并签发会话令牌")
def login(request: Request, body: LoginIn):
    db = request.app.state.db
    user = db.get_user(body.username.strip())
    if not user or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(401, "用户名或密码错误")
    cfg = request.app.state.settings
    ttl_hours = 168.0 if body.remember else float(cfg.auth_token_hours)
    token, expires_at = db.create_session(user["username"], ttl_hours)
    return {
        "token": token,
        "expires_at": expires_at,
        "user": {
            "username": user["username"],
            "display_name": user["display_name"],
            "role": user["role"],
        },
    }


@router.get("/me", summary="查询当前登录用户")
def me(request: Request):
    return require_auth(request)


@router.post("/logout", summary="退出登录并注销令牌")
def logout(request: Request):
    token = extract_token(request)
    if token:
        request.app.state.db.delete_session(token)
    return {"ok": True}
