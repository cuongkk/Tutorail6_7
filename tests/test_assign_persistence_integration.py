"""Kiểm thử tích hợp tính bền vững DB qua kết nối SQLite mới (thống nhất Phần 5 Người 3)."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from src.auth.security import hash_password
from src.config import AppConfig
from src.db.database import create_session_factory, init_db
from src.db.models import UserModel
from src.domain.repair_job import (
    JobPriority,
    JobStatus,
    NotificationChannel,
    RepairJob,
    TechnicianAvailability,
    UserRole,
)
from src.main import create_app
from tests.conftest import TEST_JWT_SECRET, TEST_PASSWORD, auth_headers


def _read_job_raw_sqlite(db_file: Path, job_id: str) -> tuple[str, str | None, str | None]:
    """Mở kết nối sqlite3 hoàn toàn mới (không dùng ORM cache) để đọc status, assignee_id, email."""
    conn = sqlite3.connect(str(db_file))
    try:
        row = conn.execute(
            "SELECT status, assignee_id, assignee_email FROM repair_jobs WHERE id = ?",
            (job_id,),
        ).fetchone()
        assert row is not None, f"Không tìm thấy phiếu {job_id} trong SQLite."
        return str(row[0]), row[1], row[2]
    finally:
        conn.close()


def _read_notifications_raw_sqlite(
    db_file: Path, job_id: str
) -> list[tuple[str, str, str, str]]:
    """Đọc trực tiếp bảng notifications từ kết nối sqlite3 độc lập."""
    conn = sqlite3.connect(str(db_file))
    try:
        rows = conn.execute(
            "SELECT recipient_id, recipient_email, message, event_key "
            "FROM notifications WHERE job_id = ?",
            (job_id,),
        ).fetchall()
        return [(str(r[0]), str(r[1]), str(r[2]), str(r[3])) for r in rows]
    finally:
        conn.close()


def _read_emails_raw_sqlite(db_file: Path, job_id: str) -> list[tuple[str, str, str]]:
    """Đọc trực tiếp bảng email_outbox từ kết nối sqlite3 độc lập."""
    conn = sqlite3.connect(str(db_file))
    try:
        rows = conn.execute(
            "SELECT recipient_email, subject, body FROM email_outbox WHERE job_id = ?",
            (job_id,),
        ).fetchall()
        return [(str(r[0]), str(r[1]), str(r[2])) for r in rows]
    finally:
        conn.close()


def test_assign_persists_status_and_assignee_in_fresh_sqlite_connection(
    tmp_path: Path,
) -> None:
    """Ca 1: Giao phiếu thành công phải lưu status + assignee_id + email trên kết nối SQLite mới."""
    db_file = tmp_path / "persistence_independent.db"
    config = AppConfig(
        app_env="test",
        database_url=f"sqlite:///{db_file.as_posix()}",
        jwt_secret_key=TEST_JWT_SECRET,
        jwt_algorithm="HS256",
        jwt_expire_minutes=60,
        demo_default_password=TEST_PASSWORD,
    )
    app = create_app(config)

    init_db(app.state.engine)
    now = datetime.now(UTC)
    coord_id = str(uuid4())
    tech_id = str(uuid4())
    tech_email = "ktv.tichhop@example.test"
    coord_email = "dieuphoi.tichhop@example.test"

    with create_session_factory(app.state.engine)() as session:
        session.add_all(
            [
                UserModel(
                    id=coord_id,
                    email=coord_email,
                    full_name="Điều phối viên Tích hợp",
                    password_hash=hash_password(TEST_PASSWORD),
                    role=UserRole.COORDINATOR.value,
                    availability=None,
                    notification_channel=None,
                    created_at=now,
                ),
                UserModel(
                    id=tech_id,
                    email=tech_email,
                    full_name="Kỹ thuật viên Tích hợp",
                    password_hash=hash_password(TEST_PASSWORD),
                    role=UserRole.TECHNICIAN.value,
                    availability=TechnicianAvailability.AVAILABLE.value,
                    notification_channel=None,
                    created_at=now,
                ),
            ]
        )
        session.commit()

    new_job = RepairJob(
        job_id=uuid4(),
        room="A101-INT",
        title="Kiểm chứng bền vững DB phòng A101",
        description="Phiếu tạo qua JobRepository thật để đối chiếu API và SQLite.",
        priority=JobPriority.HIGH,
        status=JobStatus.UNASSIGNED,
        assignee_id=None,
        assignee_email=None,
        created_at=now,
        updated_at=now,
    )
    created_job = app.state.job_repo.create_job(new_job)
    job_id_str = str(created_job.job_id)

    # Điều kiện đầu khẳng định trực tiếp trên SQLite mới
    assert _read_job_raw_sqlite(db_file, job_id_str) == ("unassigned", None, None)
    assert _read_notifications_raw_sqlite(db_file, job_id_str) == []

    # Theo dõi riêng sự kiện "đã lên lịch" tách khỏi "đã ghi vào hộp thư"
    scheduled_events: list[tuple[str, str, str, NotificationChannel | str | None]] = []
    original_dispatch = app.state.notification_dispatcher.dispatch_assignment

    def _tracked_dispatch(
        job: RepairJob,
        recipient_id: str,
        recipient_email: str,
        channel: NotificationChannel | str | None = NotificationChannel.IN_APP,
    ) -> bool:
        scheduled_events.append((str(job.job_id), recipient_id, recipient_email, channel))
        return original_dispatch(job, recipient_id, recipient_email, channel)

    app.state.notification_dispatcher.dispatch_assignment = _tracked_dispatch

    with TestClient(app) as client:
        coord_headers = auth_headers(client, coord_email)
        tech_headers = auth_headers(client, tech_email)

        resp = client.post(
            f"/jobs/{job_id_str}/assign",
            headers=coord_headers,
            json={"assignee_email": tech_email},
        )
        assert resp.status_code == 200
        assert resp.json() == {
            "job_id": job_id_str,
            "assignee_email": tech_email,
            "status": "assigned",
        }

        # Quan sát B: đọc lại qua kết nối sqlite3 mới (không qua ORM cache)
        db_status, db_assignee_id, db_assignee_email = _read_job_raw_sqlite(db_file, job_id_str)
        assert db_status == "assigned", (
            f"Lệch dữ liệu DB! API trả status='assigned' nhưng SQLite vẫn giữ status='{db_status}'"
        )
        assert db_assignee_id == tech_id
        assert db_assignee_email == tech_email

        # Bằng chứng 2a (Đã lên lịch đúng 1 lần với kênh in_app)
        assert scheduled_events == [
            (job_id_str, tech_id, tech_email, NotificationChannel.IN_APP)
        ]

        # Bằng chứng 2b (Đã ghi thật vào bảng notifications + đọc qua GET /notifications)
        db_notifs = _read_notifications_raw_sqlite(db_file, job_id_str)
        assert len(db_notifs) == 1
        assert db_notifs[0][0] == tech_id
        assert db_notifs[0][1] == tech_email
        assert "A101-INT" in db_notifs[0][2]
        assert db_notifs[0][3] == f"assign:{job_id_str}:{tech_email}"
        assert _read_emails_raw_sqlite(db_file, job_id_str) == []

        inbox_resp = client.get("/notifications", headers=tech_headers)
        assert inbox_resp.status_code == 200
        inbox_items = inbox_resp.json()
        assert len(inbox_items) == 1
        assert inbox_items[0]["job_id"] == job_id_str


def test_assign_rejected_busy_technician_preserves_db_and_zero_notifications(
    tmp_path: Path,
) -> None:
    """Ca 2 (Người 3 §5): Giao cho kỹ thuật viên BUSY (409) không đổi DB và không tạo thông báo."""
    db_file = tmp_path / "persistence_busy.db"
    config = AppConfig(
        app_env="test",
        database_url=f"sqlite:///{db_file.as_posix()}",
        jwt_secret_key=TEST_JWT_SECRET,
        jwt_algorithm="HS256",
        jwt_expire_minutes=60,
        demo_default_password=TEST_PASSWORD,
    )
    app = create_app(config)
    init_db(app.state.engine)
    now = datetime.now(UTC)

    with create_session_factory(app.state.engine)() as session:
        session.add_all(
            [
                UserModel(
                    id=str(uuid4()),
                    email="coord.busy@example.test",
                    full_name="Điều phối viên",
                    password_hash=hash_password(TEST_PASSWORD),
                    role=UserRole.COORDINATOR.value,
                    availability=None,
                    notification_channel=None,
                    created_at=now,
                ),
                UserModel(
                    id=str(uuid4()),
                    email="binh.busy@example.test",
                    full_name="Hoàng Bình (BUSY)",
                    password_hash=hash_password(TEST_PASSWORD),
                    role=UserRole.TECHNICIAN.value,
                    availability=TechnicianAvailability.BUSY.value,
                    notification_channel=None,
                    created_at=now,
                ),
            ]
        )
        session.commit()

    created_job = app.state.job_repo.create_job(
        RepairJob(
            job_id=uuid4(),
            room="A101-BUSY",
            title="Sự cố kiểm tra KTV bận",
            description="Không được thay đổi phiếu khi KTV đang bận.",
            priority=JobPriority.HIGH,
            status=JobStatus.UNASSIGNED,
            assignee_id=None,
            assignee_email=None,
            created_at=now,
            updated_at=now,
        )
    )
    job_id_str = str(created_job.job_id)

    with TestClient(app) as client:
        coord_headers = auth_headers(client, "coord.busy@example.test")
        resp = client.post(
            f"/jobs/{job_id_str}/assign",
            headers=coord_headers,
            json={"assignee_email": "binh.busy@example.test"},
        )
        assert resp.status_code == 409
        assert resp.json() == {
            "code": "TECH_UNAVAILABLE",
            "message": "Kỹ thuật viên đang bận",
        }

        assert _read_job_raw_sqlite(db_file, job_id_str) == ("unassigned", None, None)
        assert _read_notifications_raw_sqlite(db_file, job_id_str) == []
        assert _read_emails_raw_sqlite(db_file, job_id_str) == []
