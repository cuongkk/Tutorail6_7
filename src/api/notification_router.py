"""Router hộp thư thông báo nội bộ và hộp thư email giả lập cục bộ."""

from __future__ import annotations

from fastapi import APIRouter

from src.api.dependencies import CurrentUserDep, EmailOutboxRepoDep, NotificationRepoDep
from src.api.schemas import EmailMessageOut, NotificationOut

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=list[NotificationOut])
def list_my_notifications(
    current_user: CurrentUserDep,
    notification_repo: NotificationRepoDep,
) -> list[NotificationOut]:
    """Trả về hộp thư thông báo nội bộ của đúng người dùng đã xác thực."""
    items = notification_repo.list_for_recipient(current_user.id)
    return [
        NotificationOut(
            id=item.id,
            job_id=str(item.job_id),
            recipient_email=item.recipient_email,
            message=item.message,
            event_key=item.event_key,
            created_at=item.created_at,
        )
        for item in items
    ]


@router.get("/emails", response_model=list[EmailMessageOut])
def list_my_emails(
    current_user: CurrentUserDep,
    email_outbox_repo: EmailOutboxRepoDep,
) -> list[EmailMessageOut]:
    """Trả về hộp thư email giả lập cục bộ của đúng người dùng đã xác thực."""
    items = email_outbox_repo.list_for_recipient(current_user.id)
    return [
        EmailMessageOut(
            id=item.id,
            job_id=str(item.job_id),
            recipient_email=item.recipient_email,
            subject=item.subject,
            body=item.body,
            event_key=item.event_key,
            created_at=item.created_at,
        )
        for item in items
    ]
