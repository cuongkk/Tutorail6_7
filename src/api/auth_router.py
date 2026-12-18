"""Router xác thực cục bộ và hồ sơ kênh thông báo (/auth/*, /users/*)."""

from __future__ import annotations

from fastapi import APIRouter

from src.api.dependencies import (
    AppConfigDep,
    CurrentUserDep,
    JobManagementServiceDep,
    JobRepoDep,
)
from src.api.schemas import (
    LoginRequest,
    LoginResponse,
    UpdateNotificationChannelRequest,
    UserOut,
)
from src.auth.security import create_access_token, verify_password
from src.domain.repair_job import UnauthorizedError, User

router = APIRouter(prefix="/auth", tags=["auth"])
users_router = APIRouter(prefix="/users", tags=["users"])


def _to_user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        notification_channel=user.notification_channel,
    )


@router.post("/login", response_model=LoginResponse)
def login(
    payload: LoginRequest,
    config: AppConfigDep,
    job_repo: JobRepoDep,
) -> LoginResponse:
    """Đăng nhập bằng email và mật khẩu lưu dạng băm để nhận Bearer JWT."""
    record = job_repo.get_user_with_password_by_email(payload.email)
    if record is None:
        raise UnauthorizedError(
            "Email hoặc mật khẩu không đúng.",
            code="INVALID_CREDENTIALS",
        )
    user, password_hash = record
    if not verify_password(payload.password, password_hash):
        raise UnauthorizedError(
            "Email hoặc mật khẩu không đúng.",
            code="INVALID_CREDENTIALS",
        )

    token = create_access_token(user, config)
    return LoginResponse(
        access_token=token,
        user=_to_user_out(user),
    )


@router.get("/me", response_model=UserOut)
def get_me(current_user: CurrentUserDep) -> UserOut:
    """Trả về thông tin tài khoản hiện đang đăng nhập kèm lựa chọn kênh thông báo."""
    return _to_user_out(current_user)


@router.patch("/me/notification-channel", response_model=UserOut)
def update_my_notification_channel(
    payload: UpdateNotificationChannelRequest,
    current_user: CurrentUserDep,
    job_service: JobManagementServiceDep,
) -> UserOut:
    """Cho phép kỹ thuật viên cập nhật lựa chọn kênh nhận thông báo của chính mình."""
    updated = job_service.update_notification_channel(
        actor=current_user,
        target_user_id=current_user.id,
        channel=payload.notification_channel,
    )
    return _to_user_out(updated)


@users_router.put("/{user_id}/notification-channel", response_model=UserOut)
def update_user_notification_channel(
    user_id: str,
    payload: UpdateNotificationChannelRequest,
    current_user: CurrentUserDep,
    job_service: JobManagementServiceDep,
) -> UserOut:
    """Cập nhật kênh nhận thông báo theo user_id (chặn phía máy chủ nếu không phải chính mình)."""
    updated = job_service.update_notification_channel(
        actor=current_user,
        target_user_id=user_id,
        channel=payload.notification_channel,
    )
    return _to_user_out(updated)
