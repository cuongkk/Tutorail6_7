"""Lớp nghiệp vụ AssignJobService và JobManagementService tách biệt khỏi Router và DB."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any
from uuid import UUID, uuid4

from src.db.models import utc_now
from src.domain.repair_job import (
    ForbiddenError,
    InvalidInputError,
    JobPriority,
    JobStatus,
    NotificationChannel,
    RepairJob,
    Technician,
    User,
    UserRole,
)
from src.notification.dispatcher import NotificationDispatcher
from src.repository.job_repository import JobRepository

TaskScheduler = Callable[..., Any]


class AssignJobService:
    """Dịch vụ phân công phiếu sự cố đảm bảo RBAC, cập nhật nguyên tử và thông báo sau commit."""

    def __init__(
        self,
        job_repo: JobRepository,
        notification_dispatcher: NotificationDispatcher,
    ) -> None:
        self._job_repo = job_repo
        self._notification_dispatcher = notification_dispatcher

    def assign(
        self,
        *,
        actor: User,
        job_id: UUID,
        assignee_email: str,
        schedule_task: TaskScheduler,
    ) -> RepairJob:
        """Kiểm tra quyền, cập nhật nguyên tử rồi mới lên lịch thông báo theo kênh đã chốt."""
        if not actor.is_coordinator():
            raise ForbiddenError("Bạn không có quyền phân công phiếu sự cố.")

        updated_job = self._job_repo.assign_job_atomic(
            job_id=job_id,
            assignee_email=assignee_email,
        )

        # Chỉ lên lịch tác vụ thông báo nền SAU KHI giao dịch DB đã COMMIT thành công.
        # Không có nhánh chọn kênh trong Service: truyền kênh đã đọc sang Dispatcher.
        if updated_job.assignee_id is not None and updated_job.assignee_email is not None:
            schedule_task(
                self._notification_dispatcher.dispatch_assignment,
                updated_job,
                updated_job.assignee_id,
                updated_job.assignee_email,
                updated_job.assignee_notification_channel,
            )

        return updated_job


class JobManagementService:
    """Dịch vụ tạo và tra cứu phiếu sự cố theo quyền người dùng."""

    def __init__(self, job_repo: JobRepository) -> None:
        self._job_repo = job_repo

    def create_job(
        self,
        *,
        actor: User,
        room: str,
        title: str,
        description: str,
        priority: JobPriority,
    ) -> RepairJob:
        """Chỉ điều phối viên được tạo phiếu mới; trạng thái ban đầu luôn là unassigned."""
        if not actor.is_coordinator():
            raise ForbiddenError("Chỉ điều phối viên mới có quyền tạo phiếu sự cố.")

        clean_room = room.strip()
        clean_title = title.strip()
        clean_description = description.strip()
        if not clean_room or not clean_title or not clean_description:
            raise InvalidInputError("Các trường room, title và description không được để trống.")

        now = utc_now()
        new_job = RepairJob(
            job_id=uuid4(),
            room=clean_room,
            title=clean_title,
            description=clean_description,
            priority=priority,
            status=JobStatus.UNASSIGNED,
            assignee_id=None,
            assignee_email=None,
            created_at=now,
            updated_at=now,
        )
        return self._job_repo.create_job(new_job)

    def list_jobs(
        self,
        *,
        actor: User,
        status: JobStatus | None = None,
        priority: JobPriority | None = None,
        query: str | None = None,
    ) -> list[RepairJob]:
        """Điều phối viên xem mọi phiếu; kỹ thuật viên chỉ xem phiếu của chính mình."""
        return self._job_repo.list_jobs(
            actor=actor,
            status=status,
            priority=priority,
            query=query,
        )

    def list_technicians(self, *, actor: User) -> list[Technician]:
        """Liệt kê kỹ thuật viên cùng trạng thái sẵn sàng cho điều phối viên."""
        if not actor.is_coordinator():
            raise ForbiddenError("Chỉ điều phối viên mới có quyền xem danh sách kỹ thuật viên.")
        return self._job_repo.list_technicians()

    def update_notification_channel(
        self,
        *,
        actor: User,
        target_user_id: str,
        channel: NotificationChannel,
    ) -> User:
        """Chỉ chính kỹ thuật viên đó mới được cập nhật kênh nhận thông báo của mình."""
        if actor.role != UserRole.TECHNICIAN or actor.id != target_user_id:
            raise ForbiddenError(
                "Bạn chỉ có quyền thay đổi kênh nhận thông báo cho chính tài khoản kỹ thuật viên."
            )
        return self._job_repo.update_notification_channel(target_user_id, channel)
