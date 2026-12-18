"""Lược đồ Pydantic cho API; hỗ trợ email miền thử nghiệm (.test) và chuẩn hóa đầu vào."""

from __future__ import annotations

import re
from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from src.domain.repair_job import (
    JobPriority,
    JobStatus,
    NotificationChannel,
    TechnicianAvailability,
    UserRole,
)

# Chấp nhận email đúng cú pháp chuẩn bao gồm miền thử nghiệm như an@example.test
EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$")


def _validate_email(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("Email phải là chuỗi ký tự.")
    normalized = value.strip().lower()
    if not EMAIL_REGEX.match(normalized):
        raise ValueError("Định dạng email không hợp lệ.")
    return normalized


def _validate_non_empty(value: str, field_name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} phải là chuỗi ký tự.")
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} không được để trống.")
    return cleaned


class ErrorResponse(BaseModel):
    """Định dạng phản hồi lỗi thống nhất toàn hệ thống."""

    code: str
    message: str


class LoginRequest(BaseModel):
    """Yêu cầu đăng nhập cục bộ."""

    email: str
    password: str = Field(min_length=1)

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str) -> str:
        return _validate_email(value)


class UserOut(BaseModel):
    """Thông tin người dùng trả về sau đăng nhập và hồ sơ cá nhân."""

    id: str
    email: str
    full_name: str
    role: UserRole
    notification_channel: NotificationChannel = NotificationChannel.IN_APP


class UpdateNotificationChannelRequest(BaseModel):
    """Yêu cầu cập nhật kênh nhận thông báo của kỹ thuật viên."""

    notification_channel: NotificationChannel

    @field_validator("notification_channel", mode="before")
    @classmethod
    def check_channel(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("Kênh thông báo phải là chuỗi hợp lệ (in_app hoặc email).")
        normalized = value.strip().lower()
        if normalized not in {c.value for c in NotificationChannel}:
            raise ValueError("Kênh thông báo chỉ chấp nhận in_app hoặc email.")
        return normalized


class LoginResponse(BaseModel):
    """Phản hồi đăng nhập kèm JWT."""

    access_token: str
    token_type: str = "bearer"
    user: UserOut


class TechnicianOut(BaseModel):
    """Thông tin kỹ thuật viên và trạng thái sẵn sàng."""

    id: str
    email: str
    full_name: str
    availability: TechnicianAvailability
    notification_channel: NotificationChannel = NotificationChannel.IN_APP


class CreateJobRequest(BaseModel):
    """Yêu cầu tạo phiếu sự cố phòng học."""

    room: str = Field(max_length=64)
    title: str = Field(max_length=200)
    description: str = Field(max_length=2000)
    priority: JobPriority = JobPriority.MEDIUM

    @field_validator("room")
    @classmethod
    def check_room(cls, value: str) -> str:
        return _validate_non_empty(value, "room")

    @field_validator("title")
    @classmethod
    def check_title(cls, value: str) -> str:
        return _validate_non_empty(value, "title")

    @field_validator("description")
    @classmethod
    def check_description(cls, value: str) -> str:
        return _validate_non_empty(value, "description")


class AssignJobRequest(BaseModel):
    """Yêu cầu phân công phiếu sự cố (khớp spec_assign_job.md)."""

    assignee_email: str

    @field_validator("assignee_email")
    @classmethod
    def check_assignee_email(cls, value: str) -> str:
        return _validate_email(value)


class AssignJobResponse(BaseModel):
    """Phản hồi thành công HTTP 200 của POST /jobs/{job_id}/assign."""

    job_id: str
    assignee_email: str
    status: str


class JobOut(BaseModel):
    """Thông tin chi tiết một phiếu sự cố."""

    job_id: str
    room: str
    title: str
    description: str
    priority: JobPriority
    status: JobStatus
    assignee_email: str | None
    created_at: datetime
    updated_at: datetime


class NotificationOut(BaseModel):
    """Thông tin một bản ghi trong hộp thư thông báo cá nhân."""

    id: str
    job_id: str
    recipient_email: str
    message: str
    event_key: str
    created_at: datetime


class EmailMessageOut(BaseModel):
    """Thông tin một bản ghi email giả lập cục bộ trong hộp thư cá nhân."""

    id: str
    job_id: str
    recipient_email: str
    subject: str
    body: str
    event_key: str
    created_at: datetime
