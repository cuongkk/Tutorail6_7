"""Router xác thực cục bộ (POST /auth/login, GET /auth/me)."""

from __future__ import annotations

from fastapi import APIRouter

from src.api.dependencies import AppConfigDep, CurrentUserDep, JobRepoDep
from src.api.schemas import LoginRequest, LoginResponse, UserOut
from src.auth.security import create_access_token, verify_password
from src.domain.repair_job import UnauthorizedError

router = APIRouter(prefix="/auth", tags=["auth"])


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
        user=UserOut(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
        ),
    )


@router.get("/me", response_model=UserOut)
def get_me(current_user: CurrentUserDep) -> UserOut:
    """Trả về thông tin tài khoản hiện đang đăng nhập."""
    return UserOut(
        id=current_user.id,
        email=current_user.email,
        full_name=current_user.full_name,
        role=current_user.role,
    )
