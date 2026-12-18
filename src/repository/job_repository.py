"""Lớp trừu tượng JobRepository và bản cài đặt SQLAlchemy/SQLite với cập nhật nguyên tử."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import Engine, select, text
from sqlalchemy.orm import Session, sessionmaker

from src.db.models import RepairJobModel, UserModel, utc_now
from src.domain.repair_job import (
    AssigneeNotTechnicianError,
    JobAlreadyAssignedError,
    JobNotFoundError,
    JobPriority,
    JobStatus,
    NotificationChannel,
    RepairJob,
    Technician,
    TechnicianAvailability,
    TechnicianUnavailableError,
    User,
    UserRole,
)


def _parse_datetime(value: datetime | str) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo is not None else value.replace(tzinfo=UTC)
    parsed = datetime.fromisoformat(value)
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


def _model_to_job(model: RepairJobModel) -> RepairJob:
    return RepairJob(
        job_id=UUID(model.id),
        room=model.room,
        title=model.title,
        description=model.description,
        priority=JobPriority(model.priority),
        status=JobStatus(model.status),
        assignee_id=model.assignee_id,
        assignee_email=model.assignee_email,
        created_at=_parse_datetime(model.created_at),
        updated_at=_parse_datetime(model.updated_at),
    )


def _parse_notification_channel(value: str | None) -> NotificationChannel:
    """Chuẩn hóa kênh nhận thông báo; bản ghi cũ chưa chọn (NULL/rỗng) mặc định là in_app."""
    if not value:
        return NotificationChannel.IN_APP
    return NotificationChannel(str(value).strip().lower())


def _model_to_user(model: UserModel) -> User:
    return User(
        id=model.id,
        email=model.email,
        full_name=model.full_name,
        role=UserRole(model.role),
        notification_channel=_parse_notification_channel(model.notification_channel),
    )


def _model_to_technician(model: UserModel) -> Technician:
    return Technician(
        id=model.id,
        email=model.email,
        full_name=model.full_name,
        role=UserRole.TECHNICIAN,
        availability=TechnicianAvailability(
            model.availability or TechnicianAvailability.AVAILABLE.value
        ),
        notification_channel=_parse_notification_channel(model.notification_channel),
    )


class JobRepository(ABC):
    """Hợp đồng trừu tượng cho lưu trữ phiếu sự cố và người dùng."""

    @abstractmethod
    def get_user_with_password_by_email(self, email: str) -> tuple[User, str] | None:
        """Tìm người dùng và chuỗi mật khẩu băm theo email."""

    @abstractmethod
    def get_user_by_id(self, user_id: str) -> User | None:
        """Tìm người dùng theo mã định danh."""

    @abstractmethod
    def create_job(self, job: RepairJob) -> RepairJob:
        """Lưu phiếu sự cố mới."""

    @abstractmethod
    def list_jobs(
        self,
        actor: User,
        *,
        status: JobStatus | None = None,
        priority: JobPriority | None = None,
        query: str | None = None,
    ) -> list[RepairJob]:
        """Lấy danh sách phiếu theo quyền của actor và các bộ lọc."""

    @abstractmethod
    def get_job_by_id(self, job_id: UUID) -> RepairJob | None:
        """Đọc một phiếu theo UUID."""

    @abstractmethod
    def list_technicians(self) -> list[Technician]:
        """Liệt kê tất cả kỹ thuật viên cùng trạng thái sẵn sàng."""

    @abstractmethod
    def assign_job_atomic(self, job_id: UUID, assignee_email: str) -> RepairJob:
        """Kiểm tra điều kiện tại thời điểm ghi và phân công trong giao dịch nguyên tử."""

    @abstractmethod
    def update_notification_channel(
        self, user_id: str, channel: NotificationChannel
    ) -> User:
        """Cập nhật và lưu bền vững lựa chọn kênh nhận thông báo của người dùng."""


class SQLAlchemyJobRepository(JobRepository):
    """Bản cài đặt JobRepository trên SQLAlchemy + SQLite."""

    def __init__(self, engine: Engine, session_factory: sessionmaker[Session]) -> None:
        self._engine = engine
        self._session_factory = session_factory

    def get_user_with_password_by_email(self, email: str) -> tuple[User, str] | None:
        normalized = email.strip().lower()
        with self._session_factory() as session:
            model = session.scalar(select(UserModel).where(UserModel.email == normalized))
            if model is None:
                return None
            return _model_to_user(model), model.password_hash

    def get_user_by_id(self, user_id: str) -> User | None:
        with self._session_factory() as session:
            model = session.get(UserModel, user_id)
            if model is None:
                return None
            return _model_to_user(model)

    def create_job(self, job: RepairJob) -> RepairJob:
        with self._session_factory() as session:
            model = RepairJobModel(
                id=str(job.job_id),
                room=job.room,
                title=job.title,
                description=job.description,
                priority=job.priority.value,
                status=job.status.value,
                assignee_id=job.assignee_id,
                assignee_email=job.assignee_email,
                created_at=job.created_at,
                updated_at=job.updated_at,
            )
            session.add(model)
            session.commit()
            return _model_to_job(model)

    def list_jobs(
        self,
        actor: User,
        *,
        status: JobStatus | None = None,
        priority: JobPriority | None = None,
        query: str | None = None,
    ) -> list[RepairJob]:
        with self._session_factory() as session:
            stmt = select(RepairJobModel)
            if not actor.is_coordinator():
                stmt = stmt.where(RepairJobModel.assignee_id == actor.id)
            if status is not None:
                stmt = stmt.where(RepairJobModel.status == status.value)
            if priority is not None:
                stmt = stmt.where(RepairJobModel.priority == priority.value)
            if query:
                pattern = f"%{query.strip()}%"
                stmt = stmt.where(
                    RepairJobModel.room.ilike(pattern)
                    | RepairJobModel.title.ilike(pattern)
                    | RepairJobModel.description.ilike(pattern)
                )
            stmt = stmt.order_by(RepairJobModel.created_at.desc(), RepairJobModel.id.asc())
            rows = session.scalars(stmt).all()
            return [_model_to_job(row) for row in rows]

    def get_job_by_id(self, job_id: UUID) -> RepairJob | None:
        with self._session_factory() as session:
            model = session.get(RepairJobModel, str(job_id))
            if model is None:
                return None
            return _model_to_job(model)

    def list_technicians(self) -> list[Technician]:
        with self._session_factory() as session:
            stmt = (
                select(UserModel)
                .where(UserModel.role == UserRole.TECHNICIAN.value)
                .order_by(UserModel.full_name.asc())
            )
            rows = session.scalars(stmt).all()
            return [_model_to_technician(row) for row in rows]

    def assign_job_atomic(self, job_id: UUID, assignee_email: str) -> RepairJob:
        """Thực hiện kiểm tra và cập nhật có điều kiện trong một giao dịch BEGIN IMMEDIATE."""
        normalized_email = assignee_email.strip().lower()
        job_id_str = str(job_id)
        now = utc_now()

        with self._engine.connect().execution_options(sqlite_begin_immediate=True) as conn:
            with conn.begin():
                job_row = conn.execute(
                    text(
                        "SELECT id, room, title, description, priority, status, "
                        "assignee_id, assignee_email, created_at, updated_at "
                        "FROM repair_jobs WHERE id = :job_id"
                    ),
                    {"job_id": job_id_str},
                ).mappings().first()

                if job_row is None:
                    raise JobNotFoundError("Không tìm thấy phiếu sự cố.")

                already_assigned = (
                    job_row["status"] != JobStatus.UNASSIGNED.value
                    or job_row["assignee_id"] is not None
                )
                if already_assigned:
                    raise JobAlreadyAssignedError("Phiếu sự cố đã được phân công trước đó.")

                tech_row = conn.execute(
                    text(
                        "SELECT id, email, role, availability, notification_channel "
                        "FROM users WHERE email = :email AND role = :role"
                    ),
                    {"email": normalized_email, "role": UserRole.TECHNICIAN.value},
                ).mappings().first()

                if tech_row is None:
                    raise AssigneeNotTechnicianError("Email người nhận không thuộc kỹ thuật viên.")

                if tech_row["availability"] != TechnicianAvailability.AVAILABLE.value:
                    raise TechnicianUnavailableError("Kỹ thuật viên đang bận")

                update_result = conn.execute(
                    text(
                        "UPDATE repair_jobs "
                        "SET status = :new_status, "
                        "    assignee_id = :assignee_id, "
                        "    assignee_email = :assignee_email, "
                        "    updated_at = :updated_at "
                        "WHERE id = :job_id "
                        "  AND status = :expected_status "
                        "  AND assignee_id IS NULL"
                    ),
                    {
                        "new_status": JobStatus.ASSIGNED.value,
                        "assignee_id": tech_row["id"],
                        "assignee_email": tech_row["email"],
                        "updated_at": now.isoformat(),
                        "job_id": job_id_str,
                        "expected_status": JobStatus.UNASSIGNED.value,
                    },
                )

                if update_result.rowcount != 1:
                    raise JobAlreadyAssignedError("Phiếu sự cố đã được phân công trước đó.")

                return RepairJob(
                    job_id=UUID(job_row["id"]),
                    room=str(job_row["room"]),
                    title=str(job_row["title"]),
                    description=str(job_row["description"]),
                    priority=JobPriority(str(job_row["priority"])),
                    status=JobStatus.ASSIGNED,
                    assignee_id=str(tech_row["id"]),
                    assignee_email=str(tech_row["email"]),
                    created_at=_parse_datetime(job_row["created_at"]),
                    updated_at=now,
                    assignee_notification_channel=_parse_notification_channel(
                        tech_row["notification_channel"]
                    ),
                )

    def update_notification_channel(
        self, user_id: str, channel: NotificationChannel
    ) -> User:
        with self._session_factory() as session:
            model = session.get(UserModel, user_id)
            if model is None:
                raise AssigneeNotTechnicianError("Không tìm thấy tài khoản người dùng.")
            model.notification_channel = channel.value
            session.commit()
            session.refresh(model)
            return _model_to_user(model)
