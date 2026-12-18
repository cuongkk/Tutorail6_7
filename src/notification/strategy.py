"""Mẫu Strategy cho các kênh gửi thông báo (in_app và email cục bộ giả lập)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from uuid import uuid4

from src.db.models import utc_now
from src.domain.repair_job import EmailMessage, Notification, NotificationRecipient
from src.repository.notification_repository import EmailOutboxRepository, NotificationRepository


class NotificationStrategy(ABC):
    """Giao diện chung cho mọi chiến lược gửi thông báo (tuân thủ DIP & OCP)."""

    @abstractmethod
    def send(self, recipient: NotificationRecipient, message: str) -> bool:
        """Gửi đúng một thông báo cho người nhận; trả True nếu tạo mới, False nếu trùng sự kiện."""


class InAppNotificationStrategy(NotificationStrategy):
    """Chiến lược gửi thông báo trong ứng dụng vào bảng notifications trong SQLite."""

    def __init__(self, notification_repo: NotificationRepository) -> None:
        self._notification_repo = notification_repo

    def send(self, recipient: NotificationRecipient, message: str) -> bool:
        notification = Notification(
            id=str(uuid4()),
            job_id=recipient.job_id,
            recipient_id=recipient.recipient_id,
            recipient_email=recipient.recipient_email.strip().lower(),
            message=message,
            event_key=recipient.event_key,
            created_at=utc_now(),
        )
        return self._notification_repo.create_idempotent(notification)


class EmailNotificationStrategy(NotificationStrategy):
    """Chiến lược gửi email cục bộ vào hộp thư thử nghiệm SQLite (không dùng SMTP thật)."""

    def __init__(self, email_outbox_repo: EmailOutboxRepository) -> None:
        self._email_outbox_repo = email_outbox_repo

    def send(self, recipient: NotificationRecipient, message: str) -> bool:
        if recipient.room and recipient.title:
            subject = f"[A101] Phân công sự cố phòng {recipient.room}: {recipient.title}"
        elif recipient.room:
            subject = f"[A101] Phân công sự cố phòng {recipient.room}"
        else:
            subject = "[A101] Thông báo phân công sự cố"
        email_msg = EmailMessage(
            id=str(uuid4()),
            job_id=recipient.job_id,
            recipient_id=recipient.recipient_id,
            recipient_email=recipient.recipient_email.strip().lower(),
            subject=subject,
            body=message,
            event_key=recipient.event_key,
            created_at=utc_now(),
        )
        return self._email_outbox_repo.create_idempotent(email_msg)
