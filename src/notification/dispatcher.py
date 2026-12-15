"""Bộ gửi thông báo nội bộ chạy trong tác vụ nền với khóa chống trùng event_key."""

from __future__ import annotations

from abc import ABC, abstractmethod
from uuid import uuid4

from src.db.models import utc_now
from src.domain.repair_job import Notification, RepairJob
from src.repository.notification_repository import NotificationRepository


class NotificationDispatcher(ABC):
    """Giao diện trừu tượng cho bộ gửi thông báo (chuẩn bị cho Strategy Pattern)."""

    @abstractmethod
    def dispatch_assignment(
        self,
        job: RepairJob,
        recipient_id: str,
        recipient_email: str,
    ) -> bool:
        """Gửi thông báo phân công; trả True nếu tạo mới, False nếu sự kiện đã tồn tại."""


class InAppNotificationDispatcher(NotificationDispatcher):
    """Lưu thông báo vào hộp thư nội bộ trong SQLite bằng kết nối riêng biệt."""

    def __init__(self, notification_repo: NotificationRepository) -> None:
        self._notification_repo = notification_repo

    def dispatch_assignment(
        self,
        job: RepairJob,
        recipient_id: str,
        recipient_email: str,
    ) -> bool:
        event_key = f"assign:{job.job_id}:{recipient_email.strip().lower()}"
        message = (
            f"Bạn vừa được phân công xử lý sự cố phòng {job.room}: "
            f"\"{job.title}\" (mức ưu tiên: {job.priority.value})."
        )
        notification = Notification(
            id=str(uuid4()),
            job_id=job.job_id,
            recipient_id=recipient_id,
            recipient_email=recipient_email.strip().lower(),
            message=message,
            event_key=event_key,
            created_at=utc_now(),
        )
        return self._notification_repo.create_idempotent(notification)
