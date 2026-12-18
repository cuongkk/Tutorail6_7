"""Repository hộp thư thông báo nội bộ, mở kết nối riêng và chống ghi trùng bằng event_key."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from src.db.models import EmailOutboxModel, NotificationModel
from src.domain.repair_job import EmailMessage, Notification


def _parse_datetime(value: datetime | str) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo is not None else value.replace(tzinfo=UTC)
    parsed = datetime.fromisoformat(value)
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


def _model_to_notification(model: NotificationModel) -> Notification:
    return Notification(
        id=model.id,
        job_id=UUID(model.job_id),
        recipient_id=model.recipient_id,
        recipient_email=model.recipient_email,
        message=model.message,
        event_key=model.event_key,
        created_at=_parse_datetime(model.created_at),
    )


class NotificationRepository(ABC):
    """Hợp đồng trừu tượng cho hộp thư thông báo nội bộ."""

    @abstractmethod
    def create_idempotent(self, notification: Notification) -> bool:
        """Ghi thông báo mới trong kết nối riêng; trả False nếu event_key đã tồn tại."""

    @abstractmethod
    def list_for_recipient(self, recipient_id: str) -> list[Notification]:
        """Lấy danh sách thông báo của đúng một người nhận."""


class SQLAlchemyNotificationRepository(NotificationRepository):
    """Bản cài đặt NotificationRepository sử dụng phiên SQLAlchemy độc lập."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def create_idempotent(self, notification: Notification) -> bool:
        with self._session_factory() as session:
            model = NotificationModel(
                id=notification.id,
                job_id=str(notification.job_id),
                recipient_id=notification.recipient_id,
                recipient_email=notification.recipient_email,
                message=notification.message,
                event_key=notification.event_key,
                created_at=notification.created_at,
            )
            session.add(model)
            try:
                session.commit()
                return True
            except IntegrityError:
                session.rollback()
                return False

    def list_for_recipient(self, recipient_id: str) -> list[Notification]:
        with self._session_factory() as session:
            stmt = (
                select(NotificationModel)
                .where(NotificationModel.recipient_id == recipient_id)
                .order_by(NotificationModel.created_at.desc(), NotificationModel.id.asc())
            )
            rows = session.scalars(stmt).all()
            return [_model_to_notification(row) for row in rows]


def _model_to_email_message(model: EmailOutboxModel) -> EmailMessage:
    return EmailMessage(
        id=model.id,
        job_id=UUID(model.job_id),
        recipient_id=model.recipient_id,
        recipient_email=model.recipient_email,
        subject=model.subject,
        body=model.body,
        event_key=model.event_key,
        created_at=_parse_datetime(model.created_at),
    )


class EmailOutboxRepository(ABC):
    """Hợp đồng trừu tượng cho hộp thư email giả lập cục bộ."""

    @abstractmethod
    def create_idempotent(self, email_message: EmailMessage) -> bool:
        """Ghi thư thử cục bộ trong kết nối riêng; trả False nếu event_key đã tồn tại."""

    @abstractmethod
    def list_for_recipient(self, recipient_id: str) -> list[EmailMessage]:
        """Lấy danh sách email giả lập cục bộ của đúng một người nhận."""


class SQLAlchemyEmailOutboxRepository(EmailOutboxRepository):
    """Bản cài đặt EmailOutboxRepository lưu hộp thư email giả lập vào SQLite."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def create_idempotent(self, email_message: EmailMessage) -> bool:
        with self._session_factory() as session:
            model = EmailOutboxModel(
                id=email_message.id,
                job_id=str(email_message.job_id),
                recipient_id=email_message.recipient_id,
                recipient_email=email_message.recipient_email,
                subject=email_message.subject,
                body=email_message.body,
                event_key=email_message.event_key,
                created_at=email_message.created_at,
            )
            session.add(model)
            try:
                session.commit()
                return True
            except IntegrityError:
                session.rollback()
                return False

    def list_for_recipient(self, recipient_id: str) -> list[EmailMessage]:
        with self._session_factory() as session:
            stmt = (
                select(EmailOutboxModel)
                .where(EmailOutboxModel.recipient_id == recipient_id)
                .order_by(EmailOutboxModel.created_at.desc(), EmailOutboxModel.id.asc())
            )
            rows = session.scalars(stmt).all()
            return [_model_to_email_message(row) for row in rows]
