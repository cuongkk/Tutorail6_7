"""Bộ kiểm thử đơn vị tầng Service cho AssignJobService (Tutorial 7 — Hoạt động 1)."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest

from src.domain.repair_job import (
    AssigneeNotTechnicianError,
    ForbiddenError,
    JobAlreadyAssignedError,
    JobNotFoundError,
    JobPriority,
    JobStatus,
    NotificationChannel,
    RepairJob,
    TechnicianUnavailableError,
    User,
    UserRole,
)
from src.notification.dispatcher import NotificationDispatcher
from src.repository.job_repository import JobRepository
from src.service.job_service import AssignJobService


@pytest.fixture()
def coordinator_actor() -> User:
    return User(
        id="00000000-0000-4000-8000-000000000001",
        email="coord1@example.test",
        full_name="Nguyễn Minh (Điều phối viên 1)",
        role=UserRole.COORDINATOR,
    )


@pytest.fixture()
def technician_actor() -> User:
    return User(
        id="00000000-0000-4000-8000-000000000011",
        email="an@example.test",
        full_name="Lê An (Kỹ thuật viên)",
        role=UserRole.TECHNICIAN,
    )


@pytest.fixture()
def mock_job_repo() -> MagicMock:
    return MagicMock(spec=JobRepository)


@pytest.fixture()
def mock_dispatcher() -> MagicMock:
    return MagicMock(spec=NotificationDispatcher)


@pytest.fixture()
def mock_scheduler() -> MagicMock:
    return MagicMock()


@pytest.fixture()
def assign_service(
    mock_job_repo: MagicMock,
    mock_dispatcher: MagicMock,
) -> AssignJobService:
    return AssignJobService(
        job_repo=mock_job_repo,
        notification_dispatcher=mock_dispatcher,
    )


def _make_assigned_job(
    *,
    job_id: UUID,
    assignee_id: str = "00000000-0000-4000-8000-000000000011",
    assignee_email: str = "an@example.test",
    channel: NotificationChannel = NotificationChannel.IN_APP,
) -> RepairJob:
    now = datetime.now(UTC)
    return RepairJob(
        job_id=job_id,
        room="A101",
        title="Máy chiếu phòng A101 mất tín hiệu",
        description="Máy chiếu không lên hình trước giờ học.",
        priority=JobPriority.HIGH,
        status=JobStatus.ASSIGNED,
        assignee_id=assignee_id,
        assignee_email=assignee_email,
        created_at=now,
        updated_at=now,
        assignee_notification_channel=channel,
    )


def test_coordinator_assigns_new_job_to_available_an_schedules_single_notification(
    assign_service: AssignJobService,
    coordinator_actor: User,
    mock_job_repo: MagicMock,
    mock_dispatcher: MagicMock,
    mock_scheduler: MagicMock,
) -> None:
    job_id = uuid4()
    assigned_job = _make_assigned_job(job_id=job_id)
    call_order: list[str] = []

    def _record_repo_call(*, job_id: UUID, assignee_email: str) -> RepairJob:
        call_order.append("repo.assign_job_atomic")
        return assigned_job

    def _record_schedule(*args, **kwargs) -> None:
        call_order.append("schedule_task")

    mock_job_repo.assign_job_atomic.side_effect = _record_repo_call
    mock_scheduler.side_effect = _record_schedule

    result = assign_service.assign(
        actor=coordinator_actor,
        job_id=job_id,
        assignee_email="an@example.test",
        schedule_task=mock_scheduler,
    )

    assert result == assigned_job
    assert result.job_id == job_id
    assert result.status == JobStatus.ASSIGNED
    assert result.assignee_id == "00000000-0000-4000-8000-000000000011"
    assert result.assignee_email == "an@example.test"
    assert call_order == ["repo.assign_job_atomic", "schedule_task"]
    mock_job_repo.assign_job_atomic.assert_called_once_with(
        job_id=job_id,
        assignee_email="an@example.test",
    )
    mock_scheduler.assert_called_once_with(
        mock_dispatcher.dispatch_assignment,
        assigned_job,
        "00000000-0000-4000-8000-000000000011",
        "an@example.test",
        NotificationChannel.IN_APP,
    )
    # Đảm bảo thông báo chỉ được LÊN LỊCH nền, chưa gọi đồng bộ trong assign().
    mock_dispatcher.dispatch_assignment.assert_not_called()
    scheduled_fn, *scheduled_args = mock_scheduler.call_args.args
    scheduled_fn(*scheduled_args)
    mock_dispatcher.dispatch_assignment.assert_called_once_with(
        assigned_job,
        "00000000-0000-4000-8000-000000000011",
        "an@example.test",
        NotificationChannel.IN_APP,
    )


def test_technician_cannot_assign_job_raises_forbidden_without_repo_or_notification(
    assign_service: AssignJobService,
    technician_actor: User,
    mock_job_repo: MagicMock,
    mock_dispatcher: MagicMock,
    mock_scheduler: MagicMock,
) -> None:
    with pytest.raises(ForbiddenError) as exc_info:
        assign_service.assign(
            actor=technician_actor,
            job_id=uuid4(),
            assignee_email="an@example.test",
            schedule_task=mock_scheduler,
        )

    assert exc_info.value.status_code == 403
    assert exc_info.value.code == "FORBIDDEN"
    mock_job_repo.assign_job_atomic.assert_not_called()
    mock_scheduler.assert_not_called()
    mock_dispatcher.dispatch_assignment.assert_not_called()


def test_assign_missing_job_raises_job_not_found_without_notification(
    assign_service: AssignJobService,
    coordinator_actor: User,
    mock_job_repo: MagicMock,
    mock_dispatcher: MagicMock,
    mock_scheduler: MagicMock,
) -> None:
    job_id = uuid4()
    mock_job_repo.assign_job_atomic.side_effect = JobNotFoundError("Không tìm thấy phiếu sự cố.")

    with pytest.raises(JobNotFoundError) as exc_info:
        assign_service.assign(
            actor=coordinator_actor,
            job_id=job_id,
            assignee_email="an@example.test",
            schedule_task=mock_scheduler,
        )

    assert exc_info.value.status_code == 404
    assert exc_info.value.code == "JOB_NOT_FOUND"
    mock_job_repo.assign_job_atomic.assert_called_once_with(
        job_id=job_id,
        assignee_email="an@example.test",
    )
    mock_scheduler.assert_not_called()
    mock_dispatcher.dispatch_assignment.assert_not_called()


def test_assign_non_technician_email_raises_assignee_not_technician(
    assign_service: AssignJobService,
    coordinator_actor: User,
    mock_job_repo: MagicMock,
    mock_dispatcher: MagicMock,
    mock_scheduler: MagicMock,
) -> None:
    job_id = uuid4()
    mock_job_repo.assign_job_atomic.side_effect = AssigneeNotTechnicianError(
        "Email người nhận không thuộc kỹ thuật viên."
    )

    with pytest.raises(AssigneeNotTechnicianError) as exc_info:
        assign_service.assign(
            actor=coordinator_actor,
            job_id=job_id,
            assignee_email="coord1@example.test",
            schedule_task=mock_scheduler,
        )

    assert exc_info.value.status_code == 409
    assert exc_info.value.code == "ASSIGNEE_NOT_TECHNICIAN"
    mock_job_repo.assign_job_atomic.assert_called_once_with(
        job_id=job_id,
        assignee_email="coord1@example.test",
    )
    mock_scheduler.assert_not_called()
    mock_dispatcher.dispatch_assignment.assert_not_called()


def test_assign_to_busy_binh_raises_tech_unavailable_without_notification(
    assign_service: AssignJobService,
    coordinator_actor: User,
    mock_job_repo: MagicMock,
    mock_dispatcher: MagicMock,
    mock_scheduler: MagicMock,
) -> None:
    job_id = uuid4()
    mock_job_repo.assign_job_atomic.side_effect = TechnicianUnavailableError(
        "Kỹ thuật viên đang bận"
    )

    with pytest.raises(TechnicianUnavailableError) as exc_info:
        assign_service.assign(
            actor=coordinator_actor,
            job_id=job_id,
            assignee_email="binh@example.test",
            schedule_task=mock_scheduler,
        )

    assert exc_info.value.status_code == 409
    assert exc_info.value.code == "TECH_UNAVAILABLE"
    assert exc_info.value.message == "Kỹ thuật viên đang bận"
    mock_job_repo.assign_job_atomic.assert_called_once_with(
        job_id=job_id,
        assignee_email="binh@example.test",
    )
    mock_scheduler.assert_not_called()
    mock_dispatcher.dispatch_assignment.assert_not_called()


def test_assign_already_assigned_or_concurrent_conflict_raises_job_already_assigned(
    assign_service: AssignJobService,
    coordinator_actor: User,
    mock_job_repo: MagicMock,
    mock_dispatcher: MagicMock,
    mock_scheduler: MagicMock,
) -> None:
    job_id = uuid4()
    mock_job_repo.assign_job_atomic.side_effect = JobAlreadyAssignedError(
        "Phiếu sự cố đã được phân công trước đó."
    )

    with pytest.raises(JobAlreadyAssignedError) as exc_info:
        assign_service.assign(
            actor=coordinator_actor,
            job_id=job_id,
            assignee_email="an@example.test",
            schedule_task=mock_scheduler,
        )

    assert exc_info.value.status_code == 409
    assert exc_info.value.code == "JOB_ALREADY_ASSIGNED"
    mock_job_repo.assign_job_atomic.assert_called_once_with(
        job_id=job_id,
        assignee_email="an@example.test",
    )
    mock_scheduler.assert_not_called()
    mock_dispatcher.dispatch_assignment.assert_not_called()
