"""CLI khởi tạo database, nạp dữ liệu mẫu idempotent và đặt lại dữ liệu có xác nhận."""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import Engine, delete

from src.auth.security import hash_password
from src.config import AppConfig
from src.db.database import create_db_engine, create_session_factory, init_db
from src.db.models import EmailOutboxModel, NotificationModel, RepairJobModel, UserModel
from src.domain.repair_job import (
    JobPriority,
    JobStatus,
    TechnicianAvailability,
    UserRole,
)

# UUID chuẩn cho các phiếu mẫu (khớp Phần 14 và Phần 16).
JOB_A101_ID = UUID("11111111-1111-4111-8111-111111111111")
JOB_B204_ID = UUID("22222222-2222-4222-8222-222222222222")
JOB_C302_ID = UUID("33333333-3333-4333-8333-333333333333")

COORD_1_ID = "00000000-0000-4000-8000-000000000001"
COORD_2_ID = "00000000-0000-4000-8000-000000000002"
TECH_AN_ID = "00000000-0000-4000-8000-000000000011"
TECH_CHI_ID = "00000000-0000-4000-8000-000000000012"
TECH_BINH_ID = "00000000-0000-4000-8000-000000000013"
NOTIF_C302_ID = "00000000-0000-4000-8000-000000000101"


def seed_demo_data(engine: Engine, *, default_password: str) -> dict[str, int]:
    """Nạp dữ liệu mẫu idempotent: chạy lại nhiều lần không tạo bản sao."""
    init_db(engine)
    session_factory = create_session_factory(engine)
    base_time = datetime(2026, 12, 15, 7, 30, 0, tzinfo=UTC)

    demo_users = [
        {
            "id": COORD_1_ID,
            "email": "coord1@example.test",
            "full_name": "Nguyễn Minh (Điều phối viên 1)",
            "role": UserRole.COORDINATOR.value,
            "availability": None,
        },
        {
            "id": COORD_2_ID,
            "email": "coord2@example.test",
            "full_name": "Trần Lan (Điều phối viên 2)",
            "role": UserRole.COORDINATOR.value,
            "availability": None,
        },
        {
            "id": TECH_AN_ID,
            "email": "an@example.test",
            "full_name": "Lê An (Kỹ thuật viên)",
            "role": UserRole.TECHNICIAN.value,
            "availability": TechnicianAvailability.AVAILABLE.value,
        },
        {
            "id": TECH_CHI_ID,
            "email": "chi@example.test",
            "full_name": "Phạm Chi (Kỹ thuật viên)",
            "role": UserRole.TECHNICIAN.value,
            "availability": TechnicianAvailability.AVAILABLE.value,
        },
        {
            "id": TECH_BINH_ID,
            "email": "binh@example.test",
            "full_name": "Hoàng Bình (Kỹ thuật viên)",
            "role": UserRole.TECHNICIAN.value,
            "availability": TechnicianAvailability.BUSY.value,
        },
    ]

    demo_jobs = [
        {
            "id": str(JOB_A101_ID),
            "room": "A101",
            "title": "Máy chiếu phòng A101 mất tín hiệu",
            "description": (
                "Giảng viên báo qua nhóm chat: máy chiếu phòng A101 không lên hình "
                "trước giờ học, đã kiểm tra nguồn điện."
            ),
            "priority": JobPriority.HIGH.value,
            "status": JobStatus.UNASSIGNED.value,
            "assignee_id": None,
            "assignee_email": None,
            "created_at": base_time,
            "updated_at": base_time,
        },
        {
            "id": str(JOB_B204_ID),
            "room": "B204",
            "title": "Micro không dây phòng B204 bị rè",
            "description": "Âm thanh loa phòng B204 nhiễu và ngắt tiếng khi giảng viên di chuyển.",
            "priority": JobPriority.MEDIUM.value,
            "status": JobStatus.UNASSIGNED.value,
            "assignee_id": None,
            "assignee_email": None,
            "created_at": base_time.replace(minute=35),
            "updated_at": base_time.replace(minute=35),
        },
        {
            "id": str(JOB_C302_ID),
            "room": "C302",
            "title": "Điều hòa phòng C302 không mát",
            "description": "Máy lạnh chỉ thổi gió nhẹ, nhiệt độ phòng tăng cao trước tiết 2.",
            "priority": JobPriority.LOW.value,
            "status": JobStatus.ASSIGNED.value,
            "assignee_id": TECH_CHI_ID,
            "assignee_email": "chi@example.test",
            "created_at": base_time.replace(minute=40),
            "updated_at": base_time.replace(minute=42),
        },
    ]

    inserted = {"users": 0, "jobs": 0, "notifications": 0}

    with session_factory() as session:
        for item in demo_users:
            if session.get(UserModel, item["id"]) is None:
                session.add(
                    UserModel(
                        id=item["id"],
                        email=item["email"],
                        full_name=item["full_name"],
                        password_hash=hash_password(default_password),
                        role=item["role"],
                        availability=item["availability"],
                        notification_channel=None,
                        created_at=base_time,
                    )
                )
                inserted["users"] += 1
        session.flush()

        for item in demo_jobs:
            if session.get(RepairJobModel, item["id"]) is None:
                session.add(RepairJobModel(**item))
                inserted["jobs"] += 1
        session.flush()

        notif_event_key = f"assign:{JOB_C302_ID}:chi@example.test"
        existing_notif = session.get(NotificationModel, NOTIF_C302_ID)
        if existing_notif is None:
            session.add(
                NotificationModel(
                    id=NOTIF_C302_ID,
                    job_id=str(JOB_C302_ID),
                    recipient_id=TECH_CHI_ID,
                    recipient_email="chi@example.test",
                    message=(
                        'Bạn vừa được phân công xử lý sự cố phòng C302: '
                        '"Điều hòa phòng C302 không mát" (mức ưu tiên: low).'
                    ),
                    event_key=notif_event_key,
                    created_at=base_time.replace(minute=42),
                )
            )
            inserted["notifications"] += 1

        session.commit()

    return inserted


def reset_demo_data(engine: Engine, *, default_password: str) -> dict[str, int]:
    """Xóa toàn bộ dữ liệu hiện tại trong DB demo và nạp lại bộ dữ liệu mẫu chuẩn."""
    init_db(engine)
    session_factory = create_session_factory(engine)
    with session_factory() as session:
        session.execute(delete(EmailOutboxModel))
        session.execute(delete(NotificationModel))
        session.execute(delete(RepairJobModel))
        session.execute(delete(UserModel))
        session.commit()
    return seed_demo_data(engine, default_password=default_password)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Quản lý cơ sở dữ liệu demo cho hệ thống điều phối sự cố A101."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("init", help="Khởi tạo schema cơ sở dữ liệu SQLite.")
    subparsers.add_parser("seed", help="Nạp dữ liệu mẫu idempotent (không tạo bản sao).")

    reset_parser = subparsers.add_parser(
        "reset",
        help="Xóa sạch và nạp lại dữ liệu mẫu (bắt buộc xác nhận).",
    )
    reset_parser.add_argument(
        "--yes-reset-demo-data",
        action="store_true",
        help="Xác nhận không tương tác rằng bạn muốn xóa toàn bộ dữ liệu trong DB demo.",
    )

    args = parser.parse_args(argv)
    config = AppConfig.from_env()
    engine = create_db_engine(config.database_url)
    try:
        if args.command == "init":
            init_db(engine)
            print(f"[OK] Đã khởi tạo database tại: {config.database_url}")
            return 0

        if args.command == "seed":
            counts = seed_demo_data(engine, default_password=config.demo_default_password)
            print(
                f"[OK] Đã nạp dữ liệu mẫu idempotent tại {config.database_url}: "
                f"thêm mới {counts['users']} người dùng, {counts['jobs']} phiếu, "
                f"{counts['notifications']} thông báo."
            )
            return 0

        if args.command == "reset":
            if not args.yes_reset_demo_data:
                answer = input(
                    f"CẢNH BÁO: Thao tác này sẽ XÓA toàn bộ dữ liệu tại {config.database_url} "
                    "và nạp lại dữ liệu mẫu. Nhập 'RESET' để xác nhận: "
                ).strip()
                if answer != "RESET":
                    print("[HỦY] Không có dữ liệu nào bị thay đổi.")
                    return 1
            counts = reset_demo_data(engine, default_password=config.demo_default_password)
            print(
                f"[OK] Đã đặt lại dữ liệu mẫu tại {config.database_url}: "
                f"{counts['users']} người dùng, {counts['jobs']} phiếu, "
                f"{counts['notifications']} thông báo."
            )
            return 0
    finally:
        engine.dispose()

    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
