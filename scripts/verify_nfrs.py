"""Kịch bản đo kiểm 3 chỉ tiêu phi chức năng (NFR-01, NFR-02, NFR-03) trên máy chủ HTTP thật."""

from __future__ import annotations

import json
import math
import os
import platform
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import uvicorn
from sqlalchemy import func, select

from src.config import AppConfig
from src.db.database import create_db_engine, create_session_factory
from src.db.models import NotificationModel, RepairJobModel
from src.db.seed import seed_demo_data
from src.main import create_app

DEMO_PASSWORD = "DemoPassword123!"


def _percentile(sorted_values: list[float], pct: float) -> float:
    rank = max(1, math.ceil((pct / 100.0) * len(sorted_values)))
    return sorted_values[min(rank - 1, len(sorted_values) - 1)]


def _login(base_url: str, email: str) -> dict[str, str]:
    resp = httpx.post(
        f"{base_url}/auth/login",
        json={"email": email, "password": DEMO_PASSWORD},
        timeout=10.0,
    )
    resp.raise_for_status()
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def run_benchmark() -> dict:
    with tempfile.TemporaryDirectory(prefix="a101_nfr_") as tmp_dir:
        db_path = Path(tmp_dir) / "nfr_benchmark.db"
        config = AppConfig(
            app_env="benchmark",
            database_url=f"sqlite:///{db_path.as_posix()}",
            jwt_secret_key="benchmark-local-secret-key-at-least-32-chars",
            jwt_algorithm="HS256",
            jwt_expire_minutes=60,
            demo_default_password=DEMO_PASSWORD,
        )
        app = create_app(config)
        uv_config = uvicorn.Config(app=app, host="127.0.0.1", port=8765, log_level="error")
        server = uvicorn.Server(uv_config)
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()

        base_url = "http://127.0.0.1:8765"
        try:
            # Chờ server sẵn sàng
            for _ in range(50):
                try:
                    if httpx.get(f"{base_url}/health", timeout=1.0).status_code == 200:
                        break
                except httpx.HTTPError:
                    time.sleep(0.1)

            seed_demo_data(app.state.engine, default_password=DEMO_PASSWORD)
            coord1 = _login(base_url, "coord1@example.test")
            coord2 = _login(base_url, "coord2@example.test")
            an = _login(base_url, "an@example.test")

            # --- NFR-02: 10 cặp tranh chấp đồng thời ---
            nfr02_passed_pairs = 0
            for trial in range(1, 11):
                r = httpx.post(
                    f"{base_url}/jobs",
                    headers=coord1,
                    json={
                        "room": f"CONC-{trial:02d}",
                        "title": f"Tranh chấp #{trial}",
                        "description": "Đo NFR-02 trên HTTP thật",
                        "priority": "urgent",
                    },
                    timeout=10.0,
                )
                job_id = r.json()["job_id"]
                barrier = threading.Barrier(2)

                def _race(
                    headers: dict[str, str],
                    tech: str,
                    *,
                    target_job_id: str = job_id,
                    sync_barrier: threading.Barrier = barrier,
                ) -> tuple[int, dict]:
                    sync_barrier.wait(timeout=5.0)
                    res = httpx.post(
                        f"{base_url}/jobs/{target_job_id}/assign",
                        headers=headers,
                        json={"assignee_email": tech},
                        timeout=10.0,
                    )
                    return res.status_code, res.json()

                with ThreadPoolExecutor(max_workers=2) as pool:
                    f1 = pool.submit(_race, coord1, "an@example.test")
                    f2 = pool.submit(_race, coord2, "chi@example.test")
                    pair = [f1.result(), f2.result()]

                statuses = sorted(s for s, _ in pair)
                engine = create_db_engine(config.database_url)
                try:
                    with create_session_factory(engine)() as session:
                        row = session.get(RepairJobModel, job_id)
                        notifs = session.scalars(
                            select(NotificationModel).where(NotificationModel.job_id == job_id)
                        ).all()
                        winner = next(b for s, b in pair if s == 200)
                        if (
                            statuses == [200, 409]
                            and row is not None
                            and row.status == "assigned"
                            and row.assignee_email == winner["assignee_email"]
                            and len(notifs) == 1
                        ):
                            nfr02_passed_pairs += 1
                finally:
                    engine.dispose()

            # --- NFR-03: 20 lần giao hợp lệ, đo thời gian mở thông báo <= 5s ---
            nfr03_latencies_ms: list[float] = []
            nfr03_within_5s = 0
            for idx in range(1, 21):
                r = httpx.post(
                    f"{base_url}/jobs",
                    headers=coord1,
                    json={
                        "room": f"NTF-{idx:02d}",
                        "title": f"Đo độ trễ #{idx}",
                        "description": "Đo NFR-03 trên HTTP thật",
                        "priority": "high",
                    },
                    timeout=10.0,
                )
                job_id = r.json()["job_id"]
                assign_r = httpx.post(
                    f"{base_url}/jobs/{job_id}/assign",
                    headers=coord1,
                    json={"assignee_email": "an@example.test"},
                    timeout=10.0,
                )
                t0 = time.perf_counter()
                assert assign_r.status_code == 200
                found_ms: float | None = None
                while time.perf_counter() - t0 <= 5.0:
                    inbox = httpx.get(f"{base_url}/notifications", headers=an, timeout=10.0)
                    if any(item["job_id"] == job_id for item in inbox.json()):
                        found_ms = (time.perf_counter() - t0) * 1000.0
                        break
                    time.sleep(0.01)
                if found_ms is not None and found_ms <= 5000.0:
                    nfr03_within_5s += 1
                    nfr03_latencies_ms.append(found_ms)

            # --- NFR-01: Nạp đủ đúng 100 phiếu, warm-up 10 lần, đo 100 lần đọc ở concurrency=5 ---
            engine = create_db_engine(config.database_url)
            try:
                with create_session_factory(engine)() as session:
                    current_total = int(
                        session.scalar(select(func.count()).select_from(RepairJobModel)) or 0
                    )
            finally:
                engine.dispose()

            for i in range(100 - current_total):
                httpx.post(
                    f"{base_url}/jobs",
                    headers=coord1,
                    json={
                        "room": f"BENCH-{i:03d}",
                        "title": f"Phiếu benchmark #{i + 1}",
                        "description": "Nạp đủ 100 phiếu để đo NFR-01.",
                        "priority": "low",
                    },
                    timeout=10.0,
                ).raise_for_status()

            # Warm-up 10 lần
            with httpx.Client(base_url=base_url, headers=coord1, timeout=10.0) as warm_client:
                for _ in range(10):
                    wr = warm_client.get("/jobs")
                    assert wr.status_code == 200 and len(wr.json()) == 100

            def _read_once(_idx: int) -> float:
                t_start = time.perf_counter()
                res = httpx.get(f"{base_url}/jobs", headers=coord1, timeout=10.0)
                elapsed = (time.perf_counter() - t_start) * 1000.0
                assert res.status_code == 200 and len(res.json()) == 100
                return elapsed

            with ThreadPoolExecutor(max_workers=5) as pool:
                read_latencies = sorted(pool.map(_read_once, range(100)))

            nfr03_sorted = sorted(nfr03_latencies_ms)
            return {
                "environment": {
                    "os": f"{platform.system()} {platform.release()} ({platform.machine()})",
                    "python": platform.python_version(),
                    "logical_cpus": os.cpu_count(),
                },
                "nfr01_list_jobs_100_records_c5": {
                    "samples": len(read_latencies),
                    "p50_ms": round(_percentile(read_latencies, 50), 2),
                    "p95_ms": round(_percentile(read_latencies, 95), 2),
                    "max_ms": round(read_latencies[-1], 2),
                    "threshold_ms": 500.0,
                    "passed": _percentile(read_latencies, 95) <= 500.0,
                },
                "nfr02_concurrency_10_pairs": {
                    "passed_pairs": nfr02_passed_pairs,
                    "total_pairs": 10,
                    "passed": nfr02_passed_pairs == 10,
                },
                "nfr03_notification_latency_20_assigns": {
                    "within_5s": nfr03_within_5s,
                    "total": 20,
                    "p50_ms": round(_percentile(nfr03_sorted, 50), 2),
                    "p95_ms": round(_percentile(nfr03_sorted, 95), 2),
                    "max_ms": round(nfr03_sorted[-1], 2) if nfr03_sorted else None,
                    "passed": nfr03_within_5s >= 19,
                },
            }
        finally:
            server.should_exit = True
            thread.join(timeout=5.0)


if __name__ == "__main__":
    print(json.dumps(run_benchmark(), indent=2, ensure_ascii=False))
