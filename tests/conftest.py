"""Fixtures dùng chung cho bộ kiểm thử với cơ sở dữ liệu SQLite cô lập theo từng test."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.config import AppConfig
from src.db.seed import seed_demo_data
from src.main import create_app

TEST_PASSWORD = "DemoPassword123!"
TEST_JWT_SECRET = "test-only-secret-key-at-least-32-characters-long"


@pytest.fixture()
def test_config(tmp_path: Path) -> AppConfig:
    db_file = tmp_path / "test_a101.db"
    return AppConfig(
        app_env="test",
        database_url=f"sqlite:///{db_file.as_posix()}",
        jwt_secret_key=TEST_JWT_SECRET,
        jwt_algorithm="HS256",
        jwt_expire_minutes=60,
        demo_default_password=TEST_PASSWORD,
    )


@pytest.fixture()
def client(test_config: AppConfig) -> Iterator[TestClient]:
    app = create_app(test_config)
    with TestClient(app) as test_client:
        seed_demo_data(app.state.engine, default_password=TEST_PASSWORD)
        yield test_client


def auth_headers(client: TestClient, email: str, password: str = TEST_PASSWORD) -> dict[str, str]:
    """Đăng nhập và trả về header Authorization: Bearer <JWT>."""
    resp = client.post("/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, f"Login failed for {email}: {resp.text}"
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
