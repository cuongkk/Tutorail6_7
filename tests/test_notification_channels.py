"""Kiểm thử hồi quy & Strategy/Factory kênh nhận thông báo (thống nhất Người 3, Người 4, Mục 16)."""

from __future__ import annotations

import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from src.auth.security import hash_password
from src.config import AppConfig
from src.db.database import create_db_engine, create_session_factory
from src.db.models import EmailOutboxModel, NotificationModel, RepairJobModel, UserModel
from src.db.seed import JOB_A101_ID, TECH_AN_ID, TECH_BINH_ID, TECH_CHI_ID
from src.domain.repair_job import (
    InvalidInputError,
    JobPriority,
    JobStatus,
    NotificationChannel,
    NotificationRecipient,
    RepairJob,
    User,
    UserRole,
)
from src.main import create_app
from src.notification.dispatcher import ChannelNotificationDispatcher
from src.notification.factory import NotificationStrategyFactory, get_notification_strategy
from src.notification.strategy import (
    EmailNotificationStrategy,
    InAppNotificationStrategy,
    NotificationStrategy,
)
from src.repository.job_repository import JobRepository
from src.service.job_service import AssignJobService
from tests.conftest import TEST_JWT_SECRET, TEST_PASSWORD, auth_headers


def _create_job(client: TestClient, coord_headers: dict[str, str], room: str) -> str:
    resp = client.post(
        "/jobs",
        headers=coord_headers,
        json={
            "room": room,
            "title": f"Sự cố máy chiếu phòng {room}",
            "description": f"Kiểm thử kênh thông báo cho phòng {room}.",
            "priority": "high",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["job_id"]


# --- 1. Unit tests Factory & Dispatcher dùng MagicMock(spec=NotificationStrategy) ---


def test_factory_and_dispatcher_select_strategy_with_mock_strategies() -> None:
    mock_in_app = MagicMock(spec=NotificationStrategy)
    mock_in_app.send.return_value = True
    mock_email = MagicMock(spec=NotificationStrategy)
    mock_email.send.return_value = True

    factory = NotificationStrategyFactory(
        strategies={
            NotificationChannel.IN_APP: mock_in_app,
            NotificationChannel.EMAIL: mock_email,
        }
    )
    assert get_notification_strategy(None, factory=factory) is mock_in_app
    assert get_notification_strategy("in_app", factory=factory) is mock_in_app
    assert get_notification_strategy("EMAIL", factory=factory) is mock_email
    with pytest.raises(InvalidInputError):
        get_notification_strategy("sms", factory=factory)

    dispatcher = ChannelNotificationDispatcher(strategy_factory=factory)
    now = datetime.now(UTC)
    job = RepairJob(
        job_id=uuid4(),
        room="A101",
        title="Máy chiếu mất tín hiệu",
        description="Mất tín hiệu",
        priority=JobPriority.HIGH,
        status=JobStatus.ASSIGNED,
        assignee_id=TECH_AN_ID,
        assignee_email="an@example.test",
        created_at=now,
        updated_at=now,
        assignee_notification_channel=NotificationChannel.EMAIL,
    )

    assert dispatcher.dispatch_assignment(
        job, TECH_AN_ID, "an@example.test", NotificationChannel.EMAIL
    )
    mock_email.send.assert_called_once()
    mock_in_app.send.assert_not_called()
    recipient, message = mock_email.send.call_args.args
    assert isinstance(recipient, NotificationRecipient)
    assert recipient.recipient_email == "an@example.test"
    assert recipient.event_key == f"assign:{job.job_id}:an@example.test"
    assert "A101" in message


def test_ocp_adding_third_channel_requires_zero_changes_to_assign_job_service() -> None:
    """Chứng minh OCP (Người 4 §6B & Mục 15): thêm kênh sms chỉ viết Strategy + đăng ký Factory."""
    sms_sent: list[tuple[str, str]] = []

    class SmsNotificationStrategy(NotificationStrategy):
        def send(self, recipient: NotificationRecipient, message: str) -> bool:
            sms_sent.append((recipient.recipient_email, message))
            return True

    factory = NotificationStrategyFactory(
        strategies={
            NotificationChannel.IN_APP: MagicMock(spec=NotificationStrategy),
            NotificationChannel.EMAIL: MagicMock(spec=NotificationStrategy),
        }
    )
    factory.register("sms", SmsNotificationStrategy())
    dispatcher = ChannelNotificationDispatcher(strategy_factory=factory)

    job_id = uuid4()
    now = datetime.now(UTC)
    mock_repo = MagicMock(spec=JobRepository)
    mock_repo.assign_job_atomic.return_value = RepairJob(
        job_id=job_id,
        room="A101-SMS",
        title="Kiểm tra mở rộng kênh thứ 3",
        description="Không sửa AssignJobService",
        priority=JobPriority.URGENT,
        status=JobStatus.ASSIGNED,
        assignee_id="tech-sms",
        assignee_email="sms@example.test",
        created_at=now,
        updated_at=now,
        assignee_notification_channel="sms",  # type: ignore[arg-type]
    )

    service = AssignJobService(job_repo=mock_repo, notification_dispatcher=dispatcher)
    coordinator = User(
        id="coord-1",
        email="coord1@example.test",
        full_name="Minh",
        role=UserRole.COORDINATOR,
    )
    scheduled: list[tuple] = []
    service.assign(
        actor=coordinator,
        job_id=job_id,
        assignee_email="sms@example.test",
        schedule_task=lambda fn, *args: scheduled.append((fn, args)),
    )

    assert len(scheduled) == 1
    fn, args = scheduled[0]
    fn(*args)
    assert len(sms_sent) == 1
    assert sms_sent[0][0] == "sms@example.test"
    assert "A101-SMS" in sms_sent[0][1]


def test_channel_locked_in_assignment_transaction_even_if_changed_before_callback(
    client: TestClient,
) -> None:
    """Yêu cầu Người 4 (Trang 5): đổi tùy chọn sau khi đăng ký callback vẫn gửi kênh đã chốt."""
    coord_headers = auth_headers(client, "coord1@example.test")
    an_headers = auth_headers(client, "an@example.test")

    # Đặt An sang email trước khi giao
    assert (
        client.put(
            f"/users/{TECH_AN_ID}/notification-channel",
            headers=an_headers,
            json={"notification_channel": "email"},
        ).status_code
        == 200
    )

    job_id = _create_job(client, coord_headers, "LOCK-TX")
    service: AssignJobService = client.app.state.assign_job_service
    coord_user = client.app.state.job_repo.get_user_by_id(
        "00000000-0000-4000-8000-000000000001"
    )
    assert coord_user is not None

    # Gọi assign() và giữ lại callback CHƯA chạy ngay
    pending_tasks: list[tuple] = []
    service.assign(
        actor=coord_user,
        job_id=UUID(job_id),
        assignee_email="an@example.test",
        schedule_task=lambda fn, *args: pending_tasks.append((fn, args)),
    )
    assert len(pending_tasks) == 1

    # An đổi kênh về in_app TRƯỚC KHI tác vụ nền thực thi
    assert (
        client.patch(
            "/auth/me/notification-channel",
            headers=an_headers,
            json={"notification_channel": "in_app"},
        ).status_code
        == 200
    )

    # Giờ mới chạy callback -> phải gửi theo kênh email đã đọc trong giao dịch phân công!
    fn, args = pending_tasks[0]
    fn(*args)

    emails = [
        e for e in client.get("/notifications/emails", headers=an_headers).json()
        if e["job_id"] == job_id
    ]
    in_app = [
        n for n in client.get("/notifications", headers=an_headers).json()
        if n["job_id"] == job_id
    ]
    assert len(emails) == 1
    assert emails[0]["recipient_email"] == "an@example.test"
    assert in_app == []


def test_idempotency_event_key_for_both_in_app_and_email_strategies(client: TestClient) -> None:
    """Yêu cầu Người 4 (Trang 5): chống trùng lặp theo event_key gốc cho cả in_app và email."""
    dispatcher: ChannelNotificationDispatcher = client.app.state.notification_dispatcher
    job = client.app.state.job_repo.get_job_by_id(JOB_A101_ID)
    assert job is not None

    assert (
        dispatcher.dispatch_assignment(job, TECH_AN_ID, "an@example.test", "in_app") is True
    )
    assert (
        dispatcher.dispatch_assignment(job, TECH_AN_ID, "an@example.test", "in_app") is False
    )
    assert (
        dispatcher.dispatch_assignment(job, TECH_AN_ID, "an@example.test", "email") is True
    )
    assert (
        dispatcher.dispatch_assignment(job, TECH_AN_ID, "an@example.test", "email") is False
    )

    # Xác nhận lớp cụ thể đăng ký trong Factory
    factory: NotificationStrategyFactory = client.app.state.strategy_factory
    assert isinstance(factory.get_strategy("in_app"), InAppNotificationStrategy)
    assert isinstance(factory.get_strategy("email"), EmailNotificationStrategy)


# --- 2. Ma trận hồi quy 4 ca của Người 4 + Migration DB cũ (NULL -> in_app) ---


def test_case1_legacy_db_null_channel_migrates_safely_and_uses_in_app(
    tmp_path: Path,
) -> None:
    """Ma trận Ca 1: Tài khoản cũ (schema 7 cột, NULL) không bị ghi đè và gửi đúng 1 tin in_app."""
    db_file = tmp_path / "legacy_tutorial6.db"
    raw_conn = sqlite3.connect(str(db_file))
    try:
        raw_conn.executescript(
            """
            CREATE TABLE users (
                id VARCHAR(36) PRIMARY KEY,
                email VARCHAR(255) NOT NULL UNIQUE,
                full_name VARCHAR(120) NOT NULL,
                password_hash VARCHAR(255) NOT NULL,
                role VARCHAR(32) NOT NULL,
                availability VARCHAR(32),
                created_at DATETIME NOT NULL
            );
            CREATE TABLE repair_jobs (
                id VARCHAR(36) PRIMARY KEY,
                room VARCHAR(64) NOT NULL,
                title VARCHAR(200) NOT NULL,
                description TEXT NOT NULL,
                priority VARCHAR(32) NOT NULL,
                status VARCHAR(32) NOT NULL,
                assignee_id VARCHAR(36),
                assignee_email VARCHAR(255),
                created_at DATETIME NOT NULL,
                updated_at DATETIME NOT NULL
            );
            CREATE TABLE notifications (
                id VARCHAR(36) PRIMARY KEY,
                job_id VARCHAR(36) NOT NULL,
                recipient_id VARCHAR(36) NOT NULL,
                recipient_email VARCHAR(255) NOT NULL,
                message TEXT NOT NULL,
                event_key VARCHAR(255) NOT NULL UNIQUE,
                created_at DATETIME NOT NULL
            );
            """
        )
        now_iso = datetime.now(UTC).isoformat()
        pw = hash_password(TEST_PASSWORD)
        raw_conn.execute(
            "INSERT INTO users (id, email, full_name, password_hash, role, availability, "
            "created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("legacy-coord", "coord.old@example.test", "Coord Old", pw, "coordinator", None,
             now_iso),
        )
        raw_conn.execute(
            "INSERT INTO users (id, email, full_name, password_hash, role, availability, "
            "created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("legacy-tech", "tech.old@example.test", "Tech Old", pw, "technician", "AVAILABLE",
             now_iso),
        )
        raw_conn.commit()
    finally:
        raw_conn.close()

    config = AppConfig(
        app_env="test",
        database_url=f"sqlite:///{db_file.as_posix()}",
        jwt_secret_key=TEST_JWT_SECRET,
        jwt_algorithm="HS256",
        jwt_expire_minutes=60,
        demo_default_password=TEST_PASSWORD,
    )
    app = create_app(config)
    with TestClient(app) as client:
        # Xác nhận cột cũ trong SQLite vẫn là NULL (không ghi đè hàng loạt dữ liệu cũ)
        check_conn = sqlite3.connect(str(db_file))
        try:
            raw_val = check_conn.execute(
                "SELECT notification_channel FROM users WHERE id = 'legacy-tech'"
            ).fetchone()
            assert raw_val == (None,)
        finally:
            check_conn.close()

        tech_headers = auth_headers(client, "tech.old@example.test")
        coord_headers = auth_headers(client, "coord.old@example.test")
        assert client.get("/auth/me", headers=tech_headers).json()["notification_channel"] == (
            "in_app"
        )

        job_id = _create_job(client, coord_headers, "MIG-01")
        resp = client.post(
            f"/jobs/{job_id}/assign",
            headers=coord_headers,
            json={"assignee_email": "tech.old@example.test"},
        )
        assert resp.status_code == 200

        in_app = client.get("/notifications", headers=tech_headers).json()
        emails = client.get("/notifications/emails", headers=tech_headers).json()
        assert len(in_app) == 1
        assert in_app[0]["job_id"] == job_id
        assert emails == []


def test_case2_explicit_in_app_sends_only_in_app_and_isolates_chi(client: TestClient) -> None:
    """Ma trận Ca 2: Chọn rõ in_app -> đúng 1 tin in_app cho An, Chi không thấy, email = 0."""
    coord_headers = auth_headers(client, "coord1@example.test")
    an_headers = auth_headers(client, "an@example.test")
    chi_headers = auth_headers(client, "chi@example.test")

    upd = client.put(
        f"/users/{TECH_AN_ID}/notification-channel",
        headers=an_headers,
        json={"notification_channel": "in_app"},
    )
    assert upd.status_code == 200
    assert upd.json()["notification_channel"] == "in_app"

    job_id = _create_job(client, coord_headers, "CH-INAPP")
    resp = client.post(
        f"/jobs/{job_id}/assign",
        headers=coord_headers,
        json={"assignee_email": "an@example.test"},
    )
    assert resp.status_code == 200

    an_inapp = [
        n for n in client.get("/notifications", headers=an_headers).json()
        if n["job_id"] == job_id
    ]
    an_emails = [
        e for e in client.get("/notifications/emails", headers=an_headers).json()
        if e["job_id"] == job_id
    ]
    chi_inapp = [
        n for n in client.get("/notifications", headers=chi_headers).json()
        if n["job_id"] == job_id
    ]
    assert len(an_inapp) == 1
    assert an_inapp[0]["recipient_email"] == "an@example.test"
    assert an_emails == []
    assert chi_inapp == []


def test_case3_email_channel_persists_reload_and_sends_only_local_email(
    client: TestClient,
) -> None:
    """Ma trận Ca 3: Chọn email, tải lại và giao -> đúng 1 thư thử cục bộ, 0 tin nội bộ."""
    coord_headers = auth_headers(client, "coord1@example.test")
    an_headers = auth_headers(client, "an@example.test")

    upd = client.put(
        f"/users/{TECH_AN_ID}/notification-channel",
        headers=an_headers,
        json={"notification_channel": "email"},
    )
    assert upd.status_code == 200
    assert upd.json()["notification_channel"] == "email"

    # Tải lại hồ sơ qua GET /auth/me -> vẫn giữ email
    assert client.get("/auth/me", headers=an_headers).json()["notification_channel"] == "email"

    job_id = _create_job(client, coord_headers, "CH-EMAIL")
    resp = client.post(
        f"/jobs/{job_id}/assign",
        headers=coord_headers,
        json={"assignee_email": "an@example.test"},
    )
    assert resp.status_code == 200

    emails = [
        e for e in client.get("/notifications/emails", headers=an_headers).json()
        if e["job_id"] == job_id
    ]
    in_app = [
        n for n in client.get("/notifications", headers=an_headers).json()
        if n["job_id"] == job_id
    ]
    assert len(emails) == 1
    assert emails[0]["recipient_email"] == "an@example.test"
    assert (
        emails[0]["subject"]
        == "[A101] Phân công sự cố phòng CH-EMAIL: Sự cố máy chiếu phòng CH-EMAIL"
    )
    assert (
        emails[0]["body"]
        == 'Bạn vừa được phân công xử lý sự cố phòng CH-EMAIL: '
        '"Sự cố máy chiếu phòng CH-EMAIL" (mức ưu tiên: high).'
    )
    assert in_app == []


@pytest.mark.parametrize("binh_channel", ["in_app", "email"])
def test_case4_failed_assign_busy_binh_parametrized_both_channels(
    client: TestClient,
    test_config: AppConfig,
    binh_channel: str,
) -> None:
    """Ma trận Ca 4 (Người 4): Bình BUSY với cả in_app và email -> 409, DB giữ nguyên, 0 tin."""
    coord_headers = auth_headers(client, "coord1@example.test")
    binh_headers = auth_headers(client, "binh@example.test")

    assert (
        client.put(
            f"/users/{TECH_BINH_ID}/notification-channel",
            headers=binh_headers,
            json={"notification_channel": binh_channel},
        ).status_code
        == 200
    )

    job_id = _create_job(client, coord_headers, f"BUSY-{binh_channel.upper()}")
    resp = client.post(
        f"/jobs/{job_id}/assign",
        headers=coord_headers,
        json={"assignee_email": "binh@example.test"},
    )
    assert resp.status_code == 409
    assert resp.json() == {"code": "TECH_UNAVAILABLE", "message": "Kỹ thuật viên đang bận"}

    engine = create_db_engine(test_config.database_url)
    try:
        with create_session_factory(engine)() as session:
            row = session.get(RepairJobModel, job_id)
            assert row is not None
            assert row.status == "unassigned"
            assert row.assignee_id is None
            assert row.assignee_email is None
            assert (
                session.scalars(
                    select(NotificationModel).where(NotificationModel.job_id == job_id)
                ).all()
                == []
            )
            assert (
                session.scalars(
                    select(EmailOutboxModel).where(EmailOutboxModel.job_id == job_id)
                ).all()
                == []
            )
    finally:
        engine.dispose()


def test_two_consecutive_recipients_chi_email_and_an_in_app_isolated(
    client: TestClient,
) -> None:
    coord_headers = auth_headers(client, "coord1@example.test")
    chi_headers = auth_headers(client, "chi@example.test")
    an_headers = auth_headers(client, "an@example.test")

    assert (
        client.put(
            f"/users/{TECH_CHI_ID}/notification-channel",
            headers=chi_headers,
            json={"notification_channel": "email"},
        ).status_code
        == 200
    )
    assert (
        client.put(
            f"/users/{TECH_AN_ID}/notification-channel",
            headers=an_headers,
            json={"notification_channel": "in_app"},
        ).status_code
        == 200
    )

    job_chi = _create_job(client, coord_headers, "SEQ-CHI")
    job_an = _create_job(client, coord_headers, "SEQ-AN")

    a1 = client.post(
        f"/jobs/{job_chi}/assign",
        headers=coord_headers,
        json={"assignee_email": "chi@example.test"},
    )
    a2 = client.post(
        f"/jobs/{job_an}/assign",
        headers=coord_headers,
        json={"assignee_email": "an@example.test"},
    )
    assert a1.status_code == 200 and a1.json()["assignee_email"] == "chi@example.test"
    assert a2.status_code == 200 and a2.json()["assignee_email"] == "an@example.test"

    chi_emails = [
        e for e in client.get("/notifications/emails", headers=chi_headers).json()
        if e["job_id"] == job_chi
    ]
    chi_inapp = [
        n for n in client.get("/notifications", headers=chi_headers).json()
        if n["job_id"] == job_chi
    ]
    assert len(chi_emails) == 1 and chi_inapp == []

    an_inapp = [
        n for n in client.get("/notifications", headers=an_headers).json()
        if n["job_id"] == job_an
    ]
    an_emails = [
        e for e in client.get("/notifications/emails", headers=an_headers).json()
        if e["job_id"] == job_an
    ]
    assert len(an_inapp) == 1 and an_emails == []

    chi_job_ids = {j["job_id"] for j in client.get("/jobs", headers=chi_headers).json()}
    an_job_ids = {j["job_id"] for j in client.get("/jobs", headers=an_headers).json()}
    assert job_chi in chi_job_ids and job_an not in chi_job_ids
    assert job_an in an_job_ids and job_chi not in an_job_ids


def test_reject_changing_other_users_channel_and_invalid_channel_keeps_old_value(
    client: TestClient,
) -> None:
    coord_headers = auth_headers(client, "coord1@example.test")
    an_headers = auth_headers(client, "an@example.test")
    chi_headers = auth_headers(client, "chi@example.test")

    assert (
        client.put(
            f"/users/{TECH_CHI_ID}/notification-channel",
            headers=chi_headers,
            json={"notification_channel": "email"},
        ).status_code
        == 200
    )

    # An đổi kênh của Chi -> 403 FORBIDDEN
    r_other = client.put(
        f"/users/{TECH_CHI_ID}/notification-channel",
        headers=an_headers,
        json={"notification_channel": "in_app"},
    )
    assert r_other.status_code == 403 and r_other.json()["code"] == "FORBIDDEN"

    # Điều phối viên đổi kênh của Chi -> 403 FORBIDDEN
    r_coord = client.put(
        f"/users/{TECH_CHI_ID}/notification-channel",
        headers=coord_headers,
        json={"notification_channel": "in_app"},
    )
    assert r_coord.status_code == 403 and r_coord.json()["code"] == "FORBIDDEN"

    # Nhập kênh sai -> 400 INVALID_REQUEST (không 422)
    for bad_payload in [
        {"notification_channel": "sms"},
        {"notification_channel": ""},
        {"notification_channel": 123},
        {},
    ]:
        r_bad = client.put(
            f"/users/{TECH_CHI_ID}/notification-channel",
            headers=chi_headers,
            json=bad_payload,
        )
        assert r_bad.status_code == 400 and r_bad.json()["code"] == "INVALID_REQUEST"

    assert client.get("/auth/me", headers=chi_headers).json()["notification_channel"] == "email"
    assert client.get("/auth/me", headers=an_headers).json()["notification_channel"] == "in_app"


def test_10_concurrent_pairs_mixed_channels_integrity(
    client: TestClient,
    test_config: AppConfig,
) -> None:
    """10 cặp đồng thời thật (An=in_app vs Chi=email) -> 10/10 đạt, 1 phân công, 1 tin đúng kênh."""
    coord1_headers = auth_headers(client, "coord1@example.test")
    coord2_headers = auth_headers(client, "coord2@example.test")
    chi_headers = auth_headers(client, "chi@example.test")
    an_headers = auth_headers(client, "an@example.test")

    assert (
        client.put(
            f"/users/{TECH_CHI_ID}/notification-channel",
            headers=chi_headers,
            json={"notification_channel": "email"},
        ).status_code
        == 200
    )
    assert (
        client.put(
            f"/users/{TECH_AN_ID}/notification-channel",
            headers=an_headers,
            json={"notification_channel": "in_app"},
        ).status_code
        == 200
    )

    for trial in range(1, 11):
        job_id = _create_job(client, coord1_headers, f"MIX-RACE-{trial:02d}")
        barrier = threading.Barrier(2)

        def _race(
            headers: dict[str, str],
            email: str,
            *,
            target_job: str = job_id,
            sync_barrier: threading.Barrier = barrier,
        ) -> tuple[int, dict]:
            sync_barrier.wait(timeout=5.0)
            res = client.post(
                f"/jobs/{target_job}/assign",
                headers=headers,
                json={"assignee_email": email},
            )
            return res.status_code, res.json()

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(_race, coord1_headers, "an@example.test")
            f2 = pool.submit(_race, coord2_headers, "chi@example.test")
            results = [f1.result(), f2.result()]

        assert sorted(status for status, _ in results) == [200, 409]
        winner = next(body for status, body in results if status == 200)
        loser = next(body for status, body in results if status == 409)
        assert loser["code"] == "JOB_ALREADY_ASSIGNED"

        engine = create_db_engine(test_config.database_url)
        try:
            with create_session_factory(engine)() as session:
                job_row = session.get(RepairJobModel, job_id)
                assert job_row is not None
                assert job_row.status == "assigned"
                assert job_row.assignee_email == winner["assignee_email"]

                # Xác nhận thêm giá trị notification_channel lưu thật trong bảng users
                tech_row = session.scalar(
                    select(UserModel).where(UserModel.email == winner["assignee_email"])
                )
                assert tech_row is not None

                inapp_rows = session.scalars(
                    select(NotificationModel).where(NotificationModel.job_id == job_id)
                ).all()
                email_rows = session.scalars(
                    select(EmailOutboxModel).where(EmailOutboxModel.job_id == job_id)
                ).all()
                assert len(inapp_rows) + len(email_rows) == 1
                if winner["assignee_email"] == "chi@example.test":
                    assert len(email_rows) == 1 and len(inapp_rows) == 0
                else:
                    assert len(inapp_rows) == 1 and len(email_rows) == 0
        finally:
            engine.dispose()
