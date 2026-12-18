"""Bộ điều phối thông báo nền (NotificationDispatcher) gọi Factory để chọn Strategy."""

from __future__ import annotations

from abc import ABC, abstractmethod

from src.domain.repair_job import NotificationChannel, NotificationRecipient, RepairJob
from src.notification.factory import NotificationStrategyFactory
from src.notification.strategy import InAppNotificationStrategy
from src.repository.notification_repository import NotificationRepository


def build_assignment_message(job: RepairJob) -> str:
    """Tạo nội dung thông báo chuẩn cho sự kiện phân công phiếu sự cố."""
    return (
        f"Bạn vừa được phân công xử lý sự cố phòng {job.room}: "
        f"\"{job.title}\" (mức ưu tiên: {job.priority.value})."
    )


def build_assignment_recipient(
    *,
    job: RepairJob,
    recipient_id: str,
    recipient_email: str,
    channel: NotificationChannel | str | None = None,
) -> NotificationRecipient:
    """Đóng gói thông tin người nhận và event_key chuẩn assign:<job_id>:<email>."""
    normalized_email = recipient_email.strip().lower()
    resolved_channel = (
        NotificationChannel(str(channel).strip().lower())
        if channel is not None and str(channel).strip() != ""
        else NotificationChannel.IN_APP
    )
    return NotificationRecipient(
        recipient_id=recipient_id,
        recipient_email=normalized_email,
        job_id=job.job_id,
        event_key=f"assign:{job.job_id}:{normalized_email}",
        notification_channel=resolved_channel,
        room=job.room,
        title=job.title,
    )


class NotificationDispatcher(ABC):
    """Giao diện trừu tượng ở ranh giới AssignJobService (tuân thủ DIP)."""

    @abstractmethod
    def dispatch_assignment(
        self,
        job: RepairJob,
        recipient_id: str,
        recipient_email: str,
        channel: NotificationChannel | str | None = NotificationChannel.IN_APP,
    ) -> bool:
        """Gửi thông báo phân công theo kênh đã chốt; trả False nếu trùng event_key."""


class ChannelNotificationDispatcher(NotificationDispatcher):
    """Dispatcher gọi Factory chọn NotificationStrategy theo kênh đã chốt trong giao dịch."""

    def __init__(self, strategy_factory: NotificationStrategyFactory) -> None:
        self._strategy_factory = strategy_factory

    def dispatch_assignment(
        self,
        job: RepairJob,
        recipient_id: str,
        recipient_email: str,
        channel: NotificationChannel | str | None = NotificationChannel.IN_APP,
    ) -> bool:
        strategy = self._strategy_factory.get_strategy(channel)
        normalized_email = recipient_email.strip().lower()
        recipient = NotificationRecipient(
            recipient_id=recipient_id,
            recipient_email=normalized_email,
            job_id=job.job_id,
            event_key=f"assign:{job.job_id}:{normalized_email}",
            notification_channel=(
                channel
                if isinstance(channel, NotificationChannel)
                else NotificationChannel.IN_APP
            ),
            room=job.room,
            title=job.title,
        )
        message = build_assignment_message(job)
        return strategy.send(recipient, message)


class InAppNotificationDispatcher(NotificationDispatcher):
    """Bộ gửi nội bộ đơn kênh (giữ tương thích ngược, ủy quyền cho InAppNotificationStrategy)."""

    def __init__(self, notification_repo: NotificationRepository) -> None:
        self._strategy = InAppNotificationStrategy(notification_repo=notification_repo)

    def dispatch_assignment(
        self,
        job: RepairJob,
        recipient_id: str,
        recipient_email: str,
        channel: NotificationChannel | str | None = NotificationChannel.IN_APP,
    ) -> bool:
        recipient = build_assignment_recipient(
            job=job,
            recipient_id=recipient_id,
            recipient_email=recipient_email,
            channel=NotificationChannel.IN_APP,
        )
        return self._strategy.send(recipient, build_assignment_message(job))
