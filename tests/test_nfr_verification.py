"""Kiểm thử 3 mục tiêu phi chức năng (NFR-01 Hiệu năng, NFR-02 Toàn vẹn, NFR-03 Thông báo)."""

from __future__ import annotations

import math
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from src.config import AppConfig
from src.db.database import create_db_engine, create_session_factory
from src.db.models import NotificationModel, RepairJobModel
from tests.conftest import auth_headers


def _percentile(sorted_values: list[float], pct: float) -> float:
    if not sorted_values:
        return 0.0
    rank = max(1, math.ceil((pct / 100.0) * len(sorted_values)))
    return sorted_values[min(rank - 1, len(sorted_values) - 1)]


def test_nfr02_concurrent_assign_integrity_10_trials(
    client: TestClient, test_config: AppConfig
) -> None:
    """NFR-02: 10 lần x 2 yêu cầu đồng thời vào cùng phiếu mới -> 1 phân công, 1 thông báo."""
    coord1_headers = auth_headers(client, "coord1@example.test")
    coord2_headers = auth_headers(client, "coord2@example.test")

    for trial in range(1, 11):
        create_resp = client.post(
            "/jobs",
            headers=coord1_headers,
            json={
                "room": f"RACE-{trial:02d}",
                "title": f"Kiểm thử tranh chấp lần {trial}",
                "description": "Hai điều phối viên giao đồng thời.",
                "priority": "urgent",
            },
        )
        assert create_resp.status_code == 201
        job_id = create_resp.json()["job_id"]

        barrier = threading.Barrier(2)

        def _send_assign(
            headers: dict[str, str],
            tech_email: str,
            *,
            target_job_id: str = job_id,
            sync_barrier: threading.Barrier = barrier,
        ) -> tuple[int, dict]:
            sync_barrier.wait(timeout=5.0)
            resp = client.post(
                f"/jobs/{target_job_id}/assign",
                headers=headers,
                json={"assignee_email": tech_email},
            )
            return resp.status_code, resp.json()

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(_send_assign, coord1_headers, "an@example.test")
            f2 = pool.submit(_send_assign, coord2_headers, "chi@example.test")
            results = [f1.result(), f2.result()]

        statuses = sorted(status for status, _ in results)
        assert statuses == [200, 409], f"Trial {trial} failed: {results}"

        winner_body = next(body for status, body in results if status == 200)
        loser_body = next(body for status, body in results if status == 409)
        assert loser_body["code"] == "JOB_ALREADY_ASSIGNED"

        # Xác minh DB qua kết nối mới: đúng 1 phân công và đúng 1 thông báo cho job_id
        engine = create_db_engine(test_config.database_url)
        try:
            with create_session_factory(engine)() as session:
                job_row = session.get(RepairJobModel, job_id)
                assert job_row is not None
                assert job_row.status == "assigned"
                assert job_row.assignee_email == winner_body["assignee_email"]

                notif_rows = session.scalars(
                    select(NotificationModel).where(NotificationModel.job_id == job_id)
                ).all()
                assert len(notif_rows) == 1
                assert notif_rows[0].recipient_email == winner_body["assignee_email"]
        finally:
            engine.dispose()


def test_nfr03_notification_latency_20_assignments(client: TestClient) -> None:
    """NFR-03: 20 lần giao hợp lệ -> >= 19 thông báo mở được qua API người nhận trong <= 5 giây."""
    coord_headers = auth_headers(client, "coord1@example.test")
    an_headers = auth_headers(client, "an@example.test")

    within_sla = 0
    for idx in range(1, 21):
        created = client.post(
            "/jobs",
            headers=coord_headers,
            json={
                "room": f"LAT-{idx:02d}",
                "title": f"Đo độ trễ thông báo #{idx}",
                "description": "Kiểm chứng NFR-03.",
                "priority": "medium",
            },
        )
        assert created.status_code == 201
        job_id = created.json()["job_id"]

        assign_resp = client.post(
            f"/jobs/{job_id}/assign",
            headers=coord_headers,
            json={"assignee_email": "an@example.test"},
        )
        t_after_200 = time.perf_counter()
        assert assign_resp.status_code == 200

        found = False
        while time.perf_counter() - t_after_200 <= 5.0:
            inbox = client.get("/notifications", headers=an_headers)
            assert inbox.status_code == 200
            if any(item["job_id"] == job_id for item in inbox.json()):
                found = True
                break
            time.sleep(0.01)

        if found and (time.perf_counter() - t_after_200) <= 5.0:
            within_sla += 1

    assert within_sla >= 19


def test_nfr01_list_jobs_p95_under_500ms_with_100_jobs(
    client: TestClient, test_config: AppConfig
) -> None:
    """NFR-01: 100 phiếu, sau làm nóng, p95 của 100 lần đọc ở concurrency=5 không quá 500 ms."""
    coord_headers = auth_headers(client, "coord1@example.test")

    # Bổ sung đủ 100 phiếu (đã có 3 phiếu mẫu)
    for i in range(97):
        resp = client.post(
            "/jobs",
            headers=coord_headers,
            json={
                "room": f"P{100 + i}",
                "title": f"Sự cố kiểm năng #{i + 1}",
                "description": "Dữ liệu kiểm tra hiệu năng đọc danh sách.",
                "priority": "medium",
            },
        )
        assert resp.status_code == 201

    engine = create_db_engine(test_config.database_url)
    try:
        with create_session_factory(engine)() as session:
            total = int(session.scalar(select(func.count()).select_from(RepairJobModel)) or 0)
            assert total == 100
    finally:
        engine.dispose()

    # Warm-up 10 lần đọc
    for _ in range(10):
        r = client.get("/jobs", headers=coord_headers)
        assert r.status_code == 200
        assert len(r.json()) == 100

    # Đo 100 lần đọc ở mức 5 yêu cầu đồng thời
    def _timed_read(_idx: int) -> float:
        start = time.perf_counter()
        r = client.get("/jobs", headers=coord_headers)
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        assert r.status_code == 200
        assert len(r.json()) == 100
        return elapsed_ms

    with ThreadPoolExecutor(max_workers=5) as pool:
        latencies_ms = list(pool.map(_timed_read, range(100)))

    p95 = _percentile(sorted(latencies_ms), 95.0)
    assert p95 <= 500.0, f"p95 quá ngưỡng 500 ms: {p95:.2f} ms"
