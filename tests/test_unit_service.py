"""Unit test thuần cho AssignJobService (chứng minh tách biệt nhờ Repository Pattern)."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest

from src.domain.repair_job import (
    ForbiddenError,
    JobPriority,
    JobStatus,
    NotificationChannel,
    RepairJob,
    Technician,
    TechnicianUnavailableError,
    User,
    UserRole,
)
from src.notification.dispatcher import NotificationDispatcher
from src.repository.job_repository import JobRepository
from src.service.job_service import AssignJobService


class FakeJobRepository(JobRepository):
    """Repository giả trong bộ nhớ để kiểm thử đơn vị độc lập với SQLite."""

    def __init__(
        self,
        *,
        should_raise: Exception | None = None,
        channel: NotificationChannel = NotificationChannel.IN_APP,
    ) -> None:
        self.should_raise = should_raise
        self.channel = channel
        self.called_with: tuple[UUID, str] | None = None

    def get_user_with_password_by_email(self, email: str) -> tuple[User, str] | None:
        return None

    def get_user_by_id(self, user_id: str) -> User | None:
        return None

    def create_job(self, job: RepairJob) -> RepairJob:
        return job

    def list_jobs(self, actor, *, status=None, priority=None, query=None) -> list[RepairJob]:
        return []

    def get_job_by_id(self, job_id: UUID) -> RepairJob | None:
        return None

    def list_technicians(self) -> list[Technician]:
        return []

    def assign_job_atomic(self, job_id: UUID, assignee_email: str) -> RepairJob:
        self.called_with = (job_id, assignee_email)
        if self.should_raise is not None:
            raise self.should_raise
        now = datetime.now(UTC)
        return RepairJob(
            job_id=job_id,
            room="A101",
            title="Máy chiếu phòng A101 mất tín hiệu",
            description="Mất tín hiệu",
            priority=JobPriority.HIGH,
            status=JobStatus.ASSIGNED,
            assignee_id="tech-an",
            assignee_email=assignee_email,
            created_at=now,
            updated_at=now,
            assignee_notification_channel=self.channel,
        )

    def update_notification_channel(
        self, user_id: str, channel: NotificationChannel
    ) -> User:
        return User(
            id=user_id,
            email="an@example.test",
            full_name="An",
            role=UserRole.TECHNICIAN,
            notification_channel=channel,
        )


class SpyNotificationDispatcher(NotificationDispatcher):
    """Ghi nhận cuộc gọi gửi thông báo kèm kênh đã chốt mà không cần DB."""

    def __init__(self) -> None:
        self.calls: list[tuple[UUID, str, str, NotificationChannel | str | None]] = []

    def dispatch_assignment(
        self,
        job: RepairJob,
        recipient_id: str,
        recipient_email: str,
        channel: NotificationChannel | str | None = NotificationChannel.IN_APP,
    ) -> bool:
        self.calls.append((job.job_id, recipient_id, recipient_email, channel))
        return True


def test_assign_service_schedules_notification_only_after_success() -> None:
    repo = FakeJobRepository()
    dispatcher = SpyNotificationDispatcher()
    service = AssignJobService(repo, dispatcher)
    scheduled: list[tuple] = []

    def fake_scheduler(fn, *args) -> None:
        scheduled.append((fn, args))

    coordinator = User(
        id="coord-1",
        email="coord1@example.test",
        full_name="Minh",
        role=UserRole.COORDINATOR,
    )
    job_id = uuid4()

    updated = service.assign(
        actor=coordinator,
        job_id=job_id,
        assignee_email="an@example.test",
        schedule_task=fake_scheduler,
    )

    assert updated.status == JobStatus.ASSIGNED
    assert updated.assignee_id == "tech-an"
    assert updated.assignee_email == "an@example.test"
    assert repo.called_with == (job_id, "an@example.test")
    assert len(scheduled) == 1
    fn, args = scheduled[0]
    fn(*args)
    assert dispatcher.calls == [(job_id, "tech-an", "an@example.test", NotificationChannel.IN_APP)]


def test_assign_service_rejects_technician_before_touching_repo() -> None:
    repo = FakeJobRepository()
    dispatcher = SpyNotificationDispatcher()
    service = AssignJobService(repo, dispatcher)
    scheduled: list[tuple] = []

    tech = User(
        id="tech-an",
        email="an@example.test",
        full_name="An",
        role=UserRole.TECHNICIAN,
    )

    with pytest.raises(ForbiddenError):
        service.assign(
            actor=tech,
            job_id=uuid4(),
            assignee_email="an@example.test",
            schedule_task=lambda *a: scheduled.append(a),
        )

    assert repo.called_with is None
    assert scheduled == []
    assert dispatcher.calls == []


def test_assign_service_does_not_schedule_notification_on_repo_conflict() -> None:
    repo = FakeJobRepository(should_raise=TechnicianUnavailableError("Kỹ thuật viên đang bận"))
    dispatcher = SpyNotificationDispatcher()
    service = AssignJobService(repo, dispatcher)
    scheduled: list[tuple] = []

    coordinator = User(
        id="coord-1",
        email="coord1@example.test",
        full_name="Minh",
        role=UserRole.COORDINATOR,
    )

    with pytest.raises(TechnicianUnavailableError):
        service.assign(
            actor=coordinator,
            job_id=uuid4(),
            assignee_email="binh@example.test",
            schedule_task=lambda *a: scheduled.append(a),
        )

    assert scheduled == []
    assert dispatcher.calls == []
