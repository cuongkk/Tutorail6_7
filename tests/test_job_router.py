"""Bộ kiểm thử tầng API Router cho POST /jobs/{job_id}/assign (tách HTTP khỏi nghiệp vụ)."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import jwt
import pytest
from fastapi.testclient import TestClient

from src.auth.security import create_access_token
from src.config import AppConfig
from src.domain.repair_job import (
    AssigneeNotTechnicianError,
    ForbiddenError,
    JobAlreadyAssignedError,
    JobNotFoundError,
    JobPriority,
    JobStatus,
    RepairJob,
    TechnicianUnavailableError,
    User,
    UserRole,
)
from src.main import create_app
from src.repository.job_repository import JobRepository
from src.service.job_service import AssignJobService

ROUTER_TEST_SECRET = "router-unit-test-secret-key-at-least-32-characters"


@pytest.fixture()
def router_config(tmp_path: Path) -> AppConfig:
    db_file = tmp_path / "router_unit.db"
    return AppConfig(
        app_env="test",
        database_url=f"sqlite:///{db_file.as_posix()}",
        jwt_secret_key=ROUTER_TEST_SECRET,
        jwt_algorithm="HS256",
        jwt_expire_minutes=60,
        demo_default_password="DemoPassword123!",
    )


@pytest.fixture()
def coordinator_user() -> User:
    return User(
        id="00000000-0000-4000-8000-000000000001",
        email="coord1@example.test",
        full_name="Nguyễn Minh (Điều phối viên 1)",
        role=UserRole.COORDINATOR,
    )


@pytest.fixture()
def technician_user() -> User:
    return User(
        id="00000000-0000-4000-8000-000000000011",
        email="an@example.test",
        full_name="Lê An (Kỹ thuật viên)",
        role=UserRole.TECHNICIAN,
    )


@pytest.fixture()
def mock_repo(coordinator_user: User, technician_user: User) -> MagicMock:
    repo = MagicMock(spec=JobRepository)
    users = {
        coordinator_user.id: coordinator_user,
        technician_user.id: technician_user,
    }
    repo.get_user_by_id.side_effect = lambda uid: users.get(uid)
    return repo


@pytest.fixture()
def mock_assign_service() -> MagicMock:
    return MagicMock(spec=AssignJobService)


@pytest.fixture()
def router_client(
    router_config: AppConfig,
    mock_repo: MagicMock,
    mock_assign_service: MagicMock,
) -> Iterator[TestClient]:
    app = create_app(router_config)
    app.state.job_repo = mock_repo
    app.state.assign_job_service = mock_assign_service
    with TestClient(app) as client:
        yield client


def _bearer(user: User, config: AppConfig) -> dict[str, str]:
    token = create_access_token(user, config)
    return {"Authorization": f"Bearer {token}"}


def test_router_assign_success_returns_200_and_schedules_background_task(
    router_client: TestClient,
    router_config: AppConfig,
    coordinator_user: User,
    mock_assign_service: MagicMock,
) -> None:
    job_id = uuid4()
    now = datetime.now(UTC)
    bg_called: list[str] = []

    def _fake_assign(
        *,
        actor: User,
        job_id: UUID,
        assignee_email: str,
        schedule_task,
    ) -> RepairJob:
        schedule_task(bg_called.append, f"sent:{job_id}:{assignee_email}")
        return RepairJob(
            job_id=job_id,
            room="A101",
            title="Máy chiếu phòng A101 mất tín hiệu",
            description="Mất tín hiệu",
            priority=JobPriority.HIGH,
            status=JobStatus.ASSIGNED,
            assignee_id="00000000-0000-4000-8000-000000000011",
            assignee_email=assignee_email,
            created_at=now,
            updated_at=now,
        )

    mock_assign_service.assign.side_effect = _fake_assign

    resp = router_client.post(
        f"/jobs/{job_id}/assign",
        headers=_bearer(coordinator_user, router_config),
        json={"assignee_email": "  AN@EXAMPLE.TEST  "},
    )

    assert resp.status_code == 200
    assert resp.json() == {
        "job_id": str(job_id),
        "assignee_email": "an@example.test",
        "status": "assigned",
    }
    mock_assign_service.assign.assert_called_once()
    call_kwargs = mock_assign_service.assign.call_args.kwargs
    assert call_kwargs["actor"] == coordinator_user
    assert call_kwargs["job_id"] == job_id
    assert call_kwargs["assignee_email"] == "an@example.test"
    assert callable(call_kwargs["schedule_task"])
    assert bg_called == [f"sent:{job_id}:an@example.test"]


def test_router_missing_payload_and_bad_uuid_return_400_not_422(
    router_client: TestClient,
    router_config: AppConfig,
    coordinator_user: User,
    mock_assign_service: MagicMock,
) -> None:
    headers = _bearer(coordinator_user, router_config)
    job_id = uuid4()

    r_missing = router_client.post(f"/jobs/{job_id}/assign", headers=headers, json={})
    assert r_missing.status_code == 400
    assert r_missing.json()["code"] == "INVALID_REQUEST"
    assert r_missing.json()["message"]

    r_bad_email = router_client.post(
        f"/jobs/{job_id}/assign",
        headers=headers,
        json={"assignee_email": "not-an-email"},
    )
    assert r_bad_email.status_code == 400
    assert r_bad_email.json()["code"] == "INVALID_REQUEST"
    assert r_bad_email.json()["message"]

    r_bad_uuid = router_client.post(
        "/jobs/invalid-uuid/assign",
        headers=headers,
        json={"assignee_email": "an@example.test"},
    )
    assert r_bad_uuid.status_code == 400
    assert r_bad_uuid.json() == {
        "code": "INVALID_JOB_ID",
        "message": "Mã phiếu (job_id) không đúng định dạng UUID.",
    }
    mock_assign_service.assign.assert_not_called()


def test_router_missing_invalid_or_expired_jwt_returns_401(
    router_client: TestClient,
    mock_assign_service: MagicMock,
) -> None:
    job_id = uuid4()

    r_missing = router_client.post(
        f"/jobs/{job_id}/assign",
        json={"assignee_email": "an@example.test"},
    )
    assert r_missing.status_code == 401
    assert r_missing.json()["code"] == "UNAUTHORIZED"

    r_invalid = router_client.post(
        f"/jobs/{job_id}/assign",
        headers={"Authorization": "Bearer malformed.jwt.token"},
        json={"assignee_email": "an@example.test"},
    )
    assert r_invalid.status_code == 401
    assert r_invalid.json()["code"] == "UNAUTHORIZED"

    expired = jwt.encode(
        {
            "sub": "00000000-0000-4000-8000-000000000001",
            "email": "coord1@example.test",
            "full_name": "Minh",
            "role": "coordinator",
            "exp": int((datetime.now(UTC) - timedelta(minutes=1)).timestamp()),
        },
        ROUTER_TEST_SECRET,
        algorithm="HS256",
    )
    r_expired = router_client.post(
        f"/jobs/{job_id}/assign",
        headers={"Authorization": f"Bearer {expired}"},
        json={"assignee_email": "an@example.test"},
    )
    assert r_expired.status_code == 401
    assert r_expired.json()["code"] == "UNAUTHORIZED"
    mock_assign_service.assign.assert_not_called()


def test_router_forbidden_role_returns_403(
    router_client: TestClient,
    router_config: AppConfig,
    technician_user: User,
    mock_assign_service: MagicMock,
) -> None:
    mock_assign_service.assign.side_effect = ForbiddenError(
        "Bạn không có quyền phân công phiếu sự cố."
    )

    resp = router_client.post(
        f"/jobs/{uuid4()}/assign",
        headers=_bearer(technician_user, router_config),
        json={"assignee_email": "an@example.test"},
    )

    assert resp.status_code == 403
    assert resp.json()["code"] == "FORBIDDEN"


def test_router_missing_job_returns_404(
    router_client: TestClient,
    router_config: AppConfig,
    coordinator_user: User,
    mock_assign_service: MagicMock,
) -> None:
    mock_assign_service.assign.side_effect = JobNotFoundError("Không tìm thấy phiếu sự cố.")

    resp = router_client.post(
        f"/jobs/{uuid4()}/assign",
        headers=_bearer(coordinator_user, router_config),
        json={"assignee_email": "an@example.test"},
    )

    assert resp.status_code == 404
    assert resp.json()["code"] == "JOB_NOT_FOUND"


@pytest.mark.parametrize(
    ("error", "expected_code", "expected_message"),
    [
        (
            AssigneeNotTechnicianError("Email người nhận không thuộc kỹ thuật viên."),
            "ASSIGNEE_NOT_TECHNICIAN",
            "Email người nhận không thuộc kỹ thuật viên.",
        ),
        (
            TechnicianUnavailableError("Kỹ thuật viên đang bận"),
            "TECH_UNAVAILABLE",
            "Kỹ thuật viên đang bận",
        ),
        (
            JobAlreadyAssignedError("Phiếu sự cố đã được phân công trước đó."),
            "JOB_ALREADY_ASSIGNED",
            "Phiếu sự cố đã được phân công trước đó.",
        ),
    ],
)
def test_router_domain_conflicts_map_to_409_with_specific_reason(
    router_client: TestClient,
    router_config: AppConfig,
    coordinator_user: User,
    mock_assign_service: MagicMock,
    error: Exception,
    expected_code: str,
    expected_message: str,
) -> None:
    mock_assign_service.assign.side_effect = error

    resp = router_client.post(
        f"/jobs/{uuid4()}/assign",
        headers=_bearer(coordinator_user, router_config),
        json={"assignee_email": "binh@example.test"},
    )

    assert resp.status_code == 409
    assert resp.json() == {"code": expected_code, "message": expected_message}
