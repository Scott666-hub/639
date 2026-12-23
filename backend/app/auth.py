"""认证工具：PBKDF2-HMAC-SHA256 密码哈希与随机会话令牌（仅标准库，无额外依赖）。"""

from __future__ import annotations

import hashlib
import hmac
import secrets

PBKDF2_ROUNDS = 120_000


def hash_password(password: str, salt: str | None = None) -> str:
    """生成形如 pbkdf2_sha256$<轮数>$<盐>$<摘要> 的密码哈希。"""
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), PBKDF2_ROUNDS
    )
    return f"pbkdf2_sha256${PBKDF2_ROUNDS}${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """恒定时间校验明文密码与存储的哈希是否匹配。"""
    try:
        algo, rounds, salt, digest = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        candidate = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt), int(rounds)
        )
        return hmac.compare_digest(candidate.hex(), digest)
    except (ValueError, TypeError):
        return False


def new_token() -> str:
    """生成 256 位随机会话令牌。"""
    return secrets.token_urlsafe(32)
