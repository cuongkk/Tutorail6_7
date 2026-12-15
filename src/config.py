"""Cấu hình ứng dụng nạp từ biến môi trường, không dùng trạng thái toàn cục có thể thay đổi."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class AppConfig:
    """Cấu hình bất biến cho một thực thể ứng dụng FastAPI."""

    app_env: str
    database_url: str
    jwt_secret_key: str
    jwt_algorithm: str
    jwt_expire_minutes: int
    demo_default_password: str

    @classmethod
    def from_env(cls, load_dotenv_file: bool = True) -> AppConfig:
        """Đọc cấu hình từ môi trường (và tệp .env cục bộ nếu tồn tại)."""
        if load_dotenv_file:
            load_dotenv(override=False)

        jwt_secret = os.getenv("JWT_SECRET_KEY", "").strip()
        if not jwt_secret:
            raise RuntimeError(
                "Thiếu biến môi trường JWT_SECRET_KEY. "
                "Hãy sao chép .env.example thành .env hoặc thiết lập JWT_SECRET_KEY."
            )

        return cls(
            app_env=os.getenv("APP_ENV", "development").strip(),
            database_url=os.getenv("DATABASE_URL", "sqlite:///./a101_demo.db").strip(),
            jwt_secret_key=jwt_secret,
            jwt_algorithm=os.getenv("JWT_ALGORITHM", "HS256").strip(),
            jwt_expire_minutes=int(os.getenv("JWT_EXPIRE_MINUTES", "480")),
            demo_default_password=os.getenv("DEMO_DEFAULT_PASSWORD", "DemoPassword123!"),
        )
