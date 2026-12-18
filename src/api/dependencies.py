"""Tiêm phụ thuộc (Dependency Injection) cho FastAPI từ app.state, không dùng biến toàn cục."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request

from src.auth.security import decode_access_token
from src.config import AppConfig
from src.domain.repair_job import UnauthorizedError, User
from src.repository.job_repository import JobRepository
from src.repository.notification_repository import EmailOutboxRepository, NotificationRepository
from src.service.job_service import AssignJobService, JobManagementService


def get_app_config(request: Request) -> AppConfig:
    """Lấy cấu hình ứng dụng từ app.state."""
    return request.app.state.config  # type: ignore[no-any-return]


def get_job_repo(request: Request) -> JobRepository:
    """Lấy JobRepository đã tiêm vào app.state."""
    return request.app.state.job_repo  # type: ignore[no-any-return]


def get_notification_repo(request: Request) -> NotificationRepository:
    """Lấy NotificationRepository đã tiêm vào app.state."""
    return request.app.state.notification_repo  # type: ignore[no-any-return]


def get_email_outbox_repo(request: Request) -> EmailOutboxRepository:
    """Lấy EmailOutboxRepository đã tiêm vào app.state."""
    return request.app.state.email_outbox_repo  # type: ignore[no-any-return]


def get_assign_job_service(request: Request) -> AssignJobService:
    """Lấy AssignJobService đã tiêm vào app.state."""
    return request.app.state.assign_job_service  # type: ignore[no-any-return]


def get_job_management_service(request: Request) -> JobManagementService:
    """Lấy JobManagementService đã tiêm vào app.state."""
    return request.app.state.job_management_service  # type: ignore[no-any-return]


AppConfigDep = Annotated[AppConfig, Depends(get_app_config)]
JobRepoDep = Annotated[JobRepository, Depends(get_job_repo)]
NotificationRepoDep = Annotated[NotificationRepository, Depends(get_notification_repo)]
EmailOutboxRepoDep = Annotated[EmailOutboxRepository, Depends(get_email_outbox_repo)]
AssignJobServiceDep = Annotated[AssignJobService, Depends(get_assign_job_service)]
JobManagementServiceDep = Annotated[JobManagementService, Depends(get_job_management_service)]


def get_current_user(
    request: Request,
    config: AppConfigDep,
    job_repo: JobRepoDep,
) -> User:
    """Trích xuất Bearer JWT, xác minh chữ ký và đối chiếu người dùng thật trong DB."""
    auth_header = request.headers.get("Authorization", "")
    scheme, _, token = auth_header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise UnauthorizedError("Yêu cầu đăng nhập hoặc JWT không hợp lệ.")

    token_user = decode_access_token(token.strip(), config)
    db_user = job_repo.get_user_by_id(token_user.id)
    if db_user is None or db_user.email != token_user.email or db_user.role != token_user.role:
        raise UnauthorizedError("Yêu cầu đăng nhập hoặc JWT không hợp lệ.")
    return db_user


CurrentUserDep = Annotated[User, Depends(get_current_user)]
