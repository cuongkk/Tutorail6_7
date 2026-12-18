"""Các dataclass miền, enum trạng thái và hệ thống ngoại lệ cho hệ thống điều phối sự cố A101."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID


class UserRole(StrEnum):
    """Chỉ có đúng 2 vai người dùng trong ứng dụng: điều phối viên và kỹ thuật viên."""

    COORDINATOR = "coordinator"
    TECHNICIAN = "technician"


class TechnicianAvailability(StrEnum):
    """Trạng thái sẵn sàng nhận việc của kỹ thuật viên."""

    AVAILABLE = "AVAILABLE"
    BUSY = "BUSY"


class JobStatus(StrEnum):
    """Trạng thái vòng đời của phiếu sự cố trong phiên bản A101."""

    UNASSIGNED = "unassigned"
    ASSIGNED = "assigned"


class JobPriority(StrEnum):
    """Mức độ ưu tiên của phiếu sự cố."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class NotificationChannel(StrEnum):
    """Kênh nhận thông báo phân công mà kỹ thuật viên có thể lựa chọn."""

    IN_APP = "in_app"
    EMAIL = "email"


@dataclass(frozen=True)
class User:
    """Thực thể người dùng đã xác thực."""

    id: str
    email: str
    full_name: str
    role: UserRole
    notification_channel: NotificationChannel = NotificationChannel.IN_APP

    def is_coordinator(self) -> bool:
        """Kiểm tra người dùng có phải điều phối viên hay không."""
        return self.role == UserRole.COORDINATOR


@dataclass(frozen=True)
class Technician(User):
    """Thực thể kỹ thuật viên kế thừa User kèm trạng thái sẵn sàng."""

    availability: TechnicianAvailability = TechnicianAvailability.AVAILABLE

    def is_available(self) -> bool:
        """Kiểm tra kỹ thuật viên có đang sẵn sàng nhận phiếu hay không."""
        return self.availability == TechnicianAvailability.AVAILABLE


@dataclass(frozen=True)
class RepairJob:
    """Thực thể phiếu sự cố phòng học."""

    job_id: UUID
    room: str
    title: str
    description: str
    priority: JobPriority
    status: JobStatus
    assignee_id: str | None
    assignee_email: str | None
    created_at: datetime
    updated_at: datetime
    assignee_notification_channel: NotificationChannel = NotificationChannel.IN_APP

    def is_unassigned(self) -> bool:
        """Kiểm tra phiếu chưa được phân công."""
        return self.status == JobStatus.UNASSIGNED and self.assignee_id is None


@dataclass(frozen=True)
class Notification:
    """Thực thể thông báo nội bộ trong hộp thư cá nhân của kỹ thuật viên."""

    id: str
    job_id: UUID
    recipient_id: str
    recipient_email: str
    message: str
    event_key: str
    created_at: datetime


@dataclass(frozen=True)
class NotificationRecipient:
    """Thông tin người nhận và ngữ cảnh sự kiện truyền tới NotificationStrategy."""

    recipient_id: str
    recipient_email: str
    job_id: UUID
    event_key: str
    notification_channel: NotificationChannel = NotificationChannel.IN_APP
    room: str = ""
    title: str = ""


@dataclass(frozen=True)
class EmailMessage:
    """Bản ghi email giả lập cục bộ trong hộp thư SQLite (không dùng SMTP thật)."""

    id: str
    job_id: UUID
    recipient_id: str
    recipient_email: str
    subject: str
    body: str
    event_key: str
    created_at: datetime


class DomainError(Exception):
    """Ngoại lệ cơ sở mang mã lỗi cấu trúc và mã HTTP tương ứng."""

    status_code: int = 400
    code: str = "DOMAIN_ERROR"

    def __init__(self, message: str, *, code: str | None = None, status_code: int | None = None):
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code


class InvalidInputError(DomainError):
    """Lỗi dữ liệu đầu vào không hợp lệ (HTTP 400)."""

    status_code = 400
    code = "INVALID_REQUEST"


class UnauthorizedError(DomainError):
    """Lỗi chưa xác thực hoặc JWT không hợp lệ (HTTP 401)."""

    status_code = 401
    code = "UNAUTHORIZED"


class ForbiddenError(DomainError):
    """Lỗi không đủ quyền thực hiện thao tác (HTTP 403)."""

    status_code = 403
    code = "FORBIDDEN"


class JobNotFoundError(DomainError):
    """Lỗi không tìm thấy phiếu sự cố theo UUID hợp lệ (HTTP 404)."""

    status_code = 404
    code = "JOB_NOT_FOUND"


class AssigneeNotTechnicianError(DomainError):
    """Lỗi email người nhận không thuộc kỹ thuật viên (HTTP 409)."""

    status_code = 409
    code = "ASSIGNEE_NOT_TECHNICIAN"


class TechnicianUnavailableError(DomainError):
    """Lỗi kỹ thuật viên không sẵn sàng (BUSY) tại thời điểm ghi (HTTP 409)."""

    status_code = 409
    code = "TECH_UNAVAILABLE"


class JobAlreadyAssignedError(DomainError):
    """Lỗi phiếu đã được phân công trước đó hoặc do tranh chấp đồng thời (HTTP 409)."""

    status_code = 409
    code = "JOB_ALREADY_ASSIGNED"
