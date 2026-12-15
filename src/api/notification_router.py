"""Router hộp thư thông báo nội bộ cá nhân (GET /notifications)."""

from __future__ import annotations

from fastapi import APIRouter

from src.api.dependencies import CurrentUserDep, NotificationRepoDep
from src.api.schemas import NotificationOut

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=list[NotificationOut])
def list_my_notifications(
    current_user: CurrentUserDep,
    notification_repo: NotificationRepoDep,
) -> list[NotificationOut]:
    """Trả về hộp thư thông báo của đúng người dùng đã xác thực."""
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
