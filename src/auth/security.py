"""Băm mật khẩu bằng PBKDF2-SHA256 và ký/xác minh JWT."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from jwt import InvalidTokenError

from src.config import AppConfig
from src.domain.repair_job import UnauthorizedError, User, UserRole

PBKDF2_ITERATIONS = 120_000


def hash_password(plain_password: str, *, salt_hex: str | None = None) -> str:
    """Băm mật khẩu với muối ngẫu nhiên (PBKDF2-HMAC-SHA256)."""
    salt = bytes.fromhex(salt_hex) if salt_hex is not None else secrets.token_bytes(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        plain_password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
    )
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${derived.hex()}"


def verify_password(plain_password: str, stored_hash: str) -> bool:
    """So sánh mật khẩu an toàn thời gian hằng với chuỗi băm đã lưu."""
    parts = stored_hash.split("$")
    if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
        return False
    try:
        iterations = int(parts[1])
        salt = bytes.fromhex(parts[2])
        expected = bytes.fromhex(parts[3])
    except ValueError:
        return False

    actual = hashlib.pbkdf2_hmac(
        "sha256",
        plain_password.encode("utf-8"),
        salt,
        iterations,
    )
    return hmac.compare_digest(actual, expected)


def create_access_token(user: User, config: AppConfig) -> str:
    """Tạo JWT ký bằng khóa từ biến môi trường."""
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role.value,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=config.jwt_expire_minutes)).timestamp()),
    }
    return jwt.encode(payload, config.jwt_secret_key, algorithm=config.jwt_algorithm)


def decode_access_token(token: str, config: AppConfig) -> User:
    """Xác minh chữ ký và hạn dùng JWT, trả về đối tượng User miền."""
    try:
        payload = jwt.decode(
            token,
            config.jwt_secret_key,
            algorithms=[config.jwt_algorithm],
            options={"require": ["sub", "email", "role", "exp"]},
        )
        return User(
            id=str(payload["sub"]),
            email=str(payload["email"]),
            full_name=str(payload.get("full_name", "")),
            role=UserRole(str(payload["role"])),
        )
    except (InvalidTokenError, KeyError, ValueError) as exc:
        raise UnauthorizedError("Yêu cầu đăng nhập hoặc JWT không hợp lệ.") from exc
