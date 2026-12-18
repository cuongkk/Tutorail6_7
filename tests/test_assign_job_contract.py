"""Kiểm thử hợp đồng API (spec_assign_job.md), kịch bản Gherkin, RBAC và tính bền vững DB."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from src.config import AppConfig
from src.db.database import create_db_engine, create_session_factory
from src.db.models import NotificationModel, RepairJobModel, UserModel
from src.db.seed import (
    JOB_A101_ID,
    JOB_C302_ID,
    TECH_AN_ID,
    TECH_CHI_ID,
    reset_demo_data,
    seed_demo_data,
)
from tests.conftest import TEST_JWT_SECRET, TEST_PASSWORD, auth_headers


def _create_fresh_job(client: TestClient, coord_headers: dict[str, str], room: str) -> str:
    resp = client.post(
        "/jobs",
        headers=coord_headers,
        json={
            "room": room,
            "title": f"Sự cố phòng {room}",
            "description": "Kiểm tra tự động cho ca lỗi độc lập.",
            "priority": "high",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["job_id"]


def _count_notifications(database_url: str) -> int:
    engine = create_db_engine(database_url)
    try:
        with create_session_factory(engine)() as session:
            return int(session.scalar(select(func.count()).select_from(NotificationModel)) or 0)
    finally:
        engine.dispose()


def _read_job_fresh_connection(
    database_url: str, job_id: str
) -> tuple[str, str | None, str | None]:
    """Đọc trạng thái, assignee_id và assignee_email bằng kết nối SQLite hoàn toàn mới."""
    engine = create_db_engine(database_url)
    try:
        with create_session_factory(engine)() as session:
            row = session.get(RepairJobModel, job_id)
            assert row is not None
            return row.status, row.assignee_id, row.assignee_email
    finally:
        engine.dispose()


def test_happy_path_assign_a101_to_an_and_isolation(
    client: TestClient, test_config: AppConfig
) -> None:
    coord_headers = auth_headers(client, "coord1@example.test")
    an_headers = auth_headers(client, "an@example.test")
    chi_headers = auth_headers(client, "chi@example.test")

    # 1. Điều phối viên giao phiếu A101 cho An
    resp = client.post(
        f"/jobs/{JOB_A101_ID}/assign",
        headers=coord_headers,
        json={"assignee_email": "an@example.test"},
    )
    assert resp.status_code == 200
    assert resp.json() == {
        "job_id": str(JOB_A101_ID),
        "assignee_email": "an@example.test",
        "status": "assigned",
    }

    # 2. Đọc lại bằng kết nối DB hoàn toàn mới -> dữ liệu bền vững
    status, assignee_id, assignee_email = _read_job_fresh_connection(
        test_config.database_url, str(JOB_A101_ID)
    )
    assert status == "assigned"
    assert assignee_id == TECH_AN_ID
    assert assignee_email == "an@example.test"

    # 3. Hộp thư của An có đúng 1 thông báo mới cho A101
    an_notifs = client.get("/notifications", headers=an_headers)
    assert an_notifs.status_code == 200
    a101_notifs = [n for n in an_notifs.json() if n["job_id"] == str(JOB_A101_ID)]
    assert len(a101_notifs) == 1
    assert a101_notifs[0]["recipient_email"] == "an@example.test"
    assert "A101" in a101_notifs[0]["message"]

    # 4. An thấy phiếu A101 và không thấy phiếu C302 của Chi
    an_jobs = client.get("/jobs", headers=an_headers)
    assert an_jobs.status_code == 200
    an_job_ids = {j["job_id"] for j in an_jobs.json()}
    assert str(JOB_A101_ID) in an_job_ids
    assert str(JOB_C302_ID) not in an_job_ids

    # 5. Chi KHÔNG thấy phiếu A101 cũng như thông báo A101
    chi_jobs = client.get("/jobs", headers=chi_headers)
    assert chi_jobs.status_code == 200
    assert str(JOB_A101_ID) not in {j["job_id"] for j in chi_jobs.json()}

    chi_notifs = client.get("/notifications", headers=chi_headers)
    assert chi_notifs.status_code == 200
    assert str(JOB_A101_ID) not in {n["job_id"] for n in chi_notifs.json()}


def test_400_invalid_payload_and_invalid_uuid_never_returns_422(
    client: TestClient, test_config: AppConfig
) -> None:
    coord_headers = auth_headers(client, "coord1@example.test")
    job_id = _create_fresh_job(client, coord_headers, "D101")
    notif_before = _count_notifications(test_config.database_url)

    # Thiếu trường assignee_email -> phải là 400 (không phải 422)
    r_missing = client.post(f"/jobs/{job_id}/assign", headers=coord_headers, json={})
    assert r_missing.status_code == 400
    assert r_missing.json()["code"] == "INVALID_REQUEST"

    # Email sai định dạng -> phải là 400
    r_bad_email = client.post(
        f"/jobs/{job_id}/assign",
        headers=coord_headers,
        json={"assignee_email": "khong-phai-email"},
    )
    assert r_bad_email.status_code == 400
    assert r_bad_email.json()["code"] == "INVALID_REQUEST"

    # job_id không phải UUID -> phải là 400
    r_bad_uuid = client.post(
        "/jobs/not-a-valid-uuid/assign",
        headers=coord_headers,
        json={"assignee_email": "an@example.test"},
    )
    assert r_bad_uuid.status_code == 400
    assert r_bad_uuid.json()["code"] == "INVALID_JOB_ID"

    # Dữ liệu giữ nguyên và không có thông báo mới
    status, assignee_id, assignee_email = _read_job_fresh_connection(
        test_config.database_url, job_id
    )
    assert status == "unassigned"
    assert assignee_id is None
    assert assignee_email is None
    assert _count_notifications(test_config.database_url) == notif_before


def test_401_missing_invalid_or_expired_jwt(client: TestClient, test_config: AppConfig) -> None:
    coord_headers = auth_headers(client, "coord1@example.test")
    job_id = _create_fresh_job(client, coord_headers, "D102")
    notif_before = _count_notifications(test_config.database_url)

    # Thiếu header Authorization
    r_no_auth = client.post(f"/jobs/{job_id}/assign", json={"assignee_email": "an@example.test"})
    assert r_no_auth.status_code == 401
    assert r_no_auth.json()["code"] == "UNAUTHORIZED"

    # JWT sai chữ ký
    r_bad_jwt = client.post(
        f"/jobs/{job_id}/assign",
        headers={"Authorization": "Bearer fake.invalid.token"},
        json={"assignee_email": "an@example.test"},
    )
    assert r_bad_jwt.status_code == 401
    assert r_bad_jwt.json()["code"] == "UNAUTHORIZED"

    # JWT hết hạn
    expired_token = jwt.encode(
        {
            "sub": "00000000-0000-4000-8000-000000000001",
            "email": "coord1@example.test",
            "full_name": "Minh",
            "role": "coordinator",
            "exp": int((datetime.now(UTC) - timedelta(minutes=5)).timestamp()),
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )
    r_expired = client.post(
        f"/jobs/{job_id}/assign",
        headers={"Authorization": f"Bearer {expired_token}"},
        json={"assignee_email": "an@example.test"},
    )
    assert r_expired.status_code == 401
    assert r_expired.json()["code"] == "UNAUTHORIZED"

    status, assignee_id, assignee_email = _read_job_fresh_connection(
        test_config.database_url, job_id
    )
    assert status == "unassigned"
    assert assignee_id is None
    assert assignee_email is None
    assert _count_notifications(test_config.database_url) == notif_before


def test_403_technician_cannot_self_assign_or_create_job(
    client: TestClient, test_config: AppConfig
) -> None:
    coord_headers = auth_headers(client, "coord1@example.test")
    an_headers = auth_headers(client, "an@example.test")
    job_id = _create_fresh_job(client, coord_headers, "D103")
    notif_before = _count_notifications(test_config.database_url)

    # Kỹ thuật viên tự phân công trực tiếp qua API -> 403
    r_self = client.post(
        f"/jobs/{job_id}/assign",
        headers=an_headers,
        json={"assignee_email": "an@example.test"},
    )
    assert r_self.status_code == 403
    assert r_self.json()["code"] == "FORBIDDEN"

    # Kỹ thuật viên cố tạo phiếu -> 403
    r_create = client.post(
        "/jobs",
        headers=an_headers,
        json={
            "room": "D103",
            "title": "Kỹ thuật viên tự tạo",
            "description": "Không được phép",
            "priority": "low",
        },
    )
    assert r_create.status_code == 403
    assert r_create.json()["code"] == "FORBIDDEN"

    # Kỹ thuật viên cố xem danh sách kỹ thuật viên -> 403
    r_techs = client.get("/technicians", headers=an_headers)
    assert r_techs.status_code == 403

    status, assignee_id, assignee_email = _read_job_fresh_connection(
        test_config.database_url, job_id
    )
    assert status == "unassigned"
    assert assignee_id is None
    assert assignee_email is None
    assert _count_notifications(test_config.database_url) == notif_before


def test_404_valid_uuid_job_not_found(client: TestClient, test_config: AppConfig) -> None:
    coord_headers = auth_headers(client, "coord1@example.test")
    notif_before = _count_notifications(test_config.database_url)

    missing_uuid = "99999999-9999-4999-8999-999999999999"
    resp = client.post(
        f"/jobs/{missing_uuid}/assign",
        headers=coord_headers,
        json={"assignee_email": "an@example.test"},
    )
    assert resp.status_code == 404
    assert resp.json()["code"] == "JOB_NOT_FOUND"
    assert _count_notifications(test_config.database_url) == notif_before


def test_409_assignee_not_technician(client: TestClient, test_config: AppConfig) -> None:
    coord_headers = auth_headers(client, "coord1@example.test")
    job_id = _create_fresh_job(client, coord_headers, "D104")
    notif_before = _count_notifications(test_config.database_url)

    # Giao cho email điều phối viên
    r_coord = client.post(
        f"/jobs/{job_id}/assign",
        headers=coord_headers,
        json={"assignee_email": "coord1@example.test"},
    )
    assert r_coord.status_code == 409
    assert r_coord.json()["code"] == "ASSIGNEE_NOT_TECHNICIAN"

    # Giao cho email không tồn tại
    r_ghost = client.post(
        f"/jobs/{job_id}/assign",
        headers=coord_headers,
        json={"assignee_email": "nobody@example.test"},
    )
    assert r_ghost.status_code == 409
    assert r_ghost.json()["code"] == "ASSIGNEE_NOT_TECHNICIAN"

    status, assignee_id, assignee_email = _read_job_fresh_connection(
        test_config.database_url, job_id
    )
    assert status == "unassigned"
    assert assignee_id is None
    assert assignee_email is None
    assert _count_notifications(test_config.database_url) == notif_before


def test_409_technician_unavailable_busy(client: TestClient, test_config: AppConfig) -> None:
    coord_headers = auth_headers(client, "coord1@example.test")
    binh_headers = auth_headers(client, "binh@example.test")
    job_id = _create_fresh_job(client, coord_headers, "D105")
    notif_before = _count_notifications(test_config.database_url)

    resp = client.post(
        f"/jobs/{job_id}/assign",
        headers=coord_headers,
        json={"assignee_email": "binh@example.test"},
    )
    assert resp.status_code == 409
    assert resp.json() == {
        "code": "TECH_UNAVAILABLE",
        "message": "Kỹ thuật viên đang bận",
    }

    status, assignee_id, assignee_email = _read_job_fresh_connection(
        test_config.database_url, job_id
    )
    assert status == "unassigned"
    assert assignee_id is None
    assert assignee_email is None
    assert _count_notifications(test_config.database_url) == notif_before
    assert client.get("/notifications", headers=binh_headers).json() == []


def test_409_job_already_assigned(client: TestClient, test_config: AppConfig) -> None:
    coord_headers = auth_headers(client, "coord1@example.test")
    notif_before = _count_notifications(test_config.database_url)

    # C302 đã được giao cho Chi từ dữ liệu mẫu
    resp = client.post(
        f"/jobs/{JOB_C302_ID}/assign",
        headers=coord_headers,
        json={"assignee_email": "an@example.test"},
    )
    assert resp.status_code == 409
    assert resp.json()["code"] == "JOB_ALREADY_ASSIGNED"

    status, assignee_id, assignee_email = _read_job_fresh_connection(
        test_config.database_url, str(JOB_C302_ID)
    )
    assert status == "assigned"
    assert assignee_id == TECH_CHI_ID
    assert assignee_email == "chi@example.test"
    assert _count_notifications(test_config.database_url) == notif_before


def test_notification_dispatcher_idempotency(client: TestClient) -> None:
    dispatcher = client.app.state.notification_dispatcher
    job = client.app.state.job_repo.get_job_by_id(UUID(str(JOB_A101_ID)))
    assert job is not None

    first = dispatcher.dispatch_assignment(
        job,
        "00000000-0000-4000-8000-000000000011",
        "an@example.test",
    )
    second = dispatcher.dispatch_assignment(
        job,
        "00000000-0000-4000-8000-000000000011",
        "an@example.test",
    )
    assert first is True
    assert second is False


def test_seed_idempotency_reset_and_hashed_passwords(
    client: TestClient, test_config: AppConfig
) -> None:
    engine = client.app.state.engine

    # Chạy seed lại không tạo bản sao
    second_seed = seed_demo_data(engine, default_password=TEST_PASSWORD)
    assert second_seed == {"users": 0, "jobs": 0, "notifications": 0}

    # Kiểm tra mật khẩu trong DB lưu dạng băm và chỉ có 2 vai trò
    with create_session_factory(engine)() as session:
        users = session.scalars(select(UserModel)).all()
        assert len(users) == 5
        assert {u.role for u in users} == {"coordinator", "technician"}
        for user in users:
            assert user.password_hash.startswith("pbkdf2_sha256$")
            assert TEST_PASSWORD not in user.password_hash

    # Đặt lại dữ liệu mẫu bằng hàm reset riêng
    reset_counts = reset_demo_data(engine, default_password=TEST_PASSWORD)
    assert reset_counts == {"users": 5, "jobs": 3, "notifications": 1}


def test_filters_and_create_job_validation(client: TestClient) -> None:
    coord_headers = auth_headers(client, "coord1@example.test")

    # Chuỗi toàn khoảng trắng -> 400
    bad = client.post(
        "/jobs",
        headers=coord_headers,
        json={"room": "   ", "title": "Tiêu đề", "description": "Mô tả", "priority": "high"},
    )
    assert bad.status_code == 400
    assert bad.json()["code"] == "INVALID_REQUEST"

    # Lọc danh sách theo status, priority và từ khóa q
    unassigned = client.get("/jobs?status=unassigned", headers=coord_headers)
    assert unassigned.status_code == 200
    assert all(item["status"] == "unassigned" for item in unassigned.json())

    a101_search = client.get("/jobs?q=A101&priority=high", headers=coord_headers)
    assert a101_search.status_code == 200
    assert len(a101_search.json()) == 1
    assert a101_search.json()[0]["room"] == "A101"


def test_auth_login_errors_me_health_and_ui_root(client: TestClient) -> None:
    # Health và trang UI gốc cùng nguồn
    assert client.get("/health").json() == {"status": "ok"}
    root = client.get("/")
    assert root.status_code == 200
    assert "A101 Helpdesk" in root.text

    # Sai mật khẩu hoặc email không tồn tại -> 401 INVALID_CREDENTIALS
    wrong_pw = client.post(
        "/auth/login",
        json={"email": "coord1@example.test", "password": "WrongPassword!"},
    )
    assert wrong_pw.status_code == 401
    assert wrong_pw.json()["code"] == "INVALID_CREDENTIALS"

    unknown_user = client.post(
        "/auth/login",
        json={"email": "unknown@example.test", "password": TEST_PASSWORD},
    )
    assert unknown_user.status_code == 401
    assert unknown_user.json()["code"] == "INVALID_CREDENTIALS"

    # GET /auth/me và GET /technicians cho điều phối viên
    coord_headers = auth_headers(client, "coord1@example.test")
    me = client.get("/auth/me", headers=coord_headers)
    assert me.status_code == 200
    assert me.json()["email"] == "coord1@example.test"
    assert me.json()["role"] == "coordinator"

    techs = client.get("/technicians", headers=coord_headers)
    assert techs.status_code == 200
    by_email = {t["email"]: t["availability"] for t in techs.json()}
    assert by_email == {
        "an@example.test": "AVAILABLE",
        "chi@example.test": "AVAILABLE",
        "binh@example.test": "BUSY",
    }
