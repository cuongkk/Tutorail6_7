"""Kịch bản đối chiếu phản hồi API phân công A101 với dữ liệu đọc lại bằng kết nối SQLite mới."""

from __future__ import annotations

import argparse
import sqlite3
import sys

import httpx

from src.db.seed import JOB_A101_ID

DEFAULT_PASSWORD = "DemoPassword123!"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Giao phiếu A101 cho An qua API rồi đối chiếu với SQLite qua kết nối mới."
    )
    parser.add_argument("--base-url", default="http://127.0.0.1:8000", help="URL máy chủ A101.")
    parser.add_argument("--db", default="./a101_demo.db", help="Đường dẫn tệp SQLite.")
    parser.add_argument("--job-id", default=str(JOB_A101_ID), help="UUID phiếu cần giao.")
    parser.add_argument("--assignee", default="an@example.test", help="Email kỹ thuật viên nhận.")
    parser.add_argument("--password", default=DEFAULT_PASSWORD, help="Mật khẩu tài khoản mẫu.")
    args = parser.parse_args(argv)

    login_resp = httpx.post(
        f"{args.base_url}/auth/login",
        json={"email": "coord1@example.test", "password": args.password},
        timeout=10.0,
    )
    login_resp.raise_for_status()
    headers = {"Authorization": f"Bearer {login_resp.json()['access_token']}"}

    assign_resp = httpx.post(
        f"{args.base_url}/jobs/{args.job_id}/assign",
        headers=headers,
        json={"assignee_email": args.assignee},
        timeout=10.0,
    )
    print(f"[QUAN SÁT A — API] HTTP {assign_resp.status_code}: {assign_resp.text}")
    if assign_resp.status_code != 200:
        return 1
    api_body = assign_resp.json()

    conn = sqlite3.connect(args.db)
    try:
        row = conn.execute(
            "SELECT status, assignee_id, assignee_email FROM repair_jobs WHERE id = ?",
            (args.job_id,),
        ).fetchone()
    finally:
        conn.close()

    if row is None:
        print(f"[QUAN SÁT B — SQLite] KHÔNG TÌM THẤY phiếu {args.job_id}")
        return 1

    db_status, db_assignee_id, db_assignee_email = row
    print(
        f"[QUAN SÁT B — SQLite mới] status={db_status!r}, "
        f"assignee_id={db_assignee_id!r}, assignee_email={db_assignee_email!r}"
    )

    matched = (
        db_status == api_body["status"]
        and db_assignee_email == api_body["assignee_email"]
        and db_assignee_id is not None
    )
    if matched:
        print("[KẾT LUẬN] KHỚP — Dữ liệu trong SQLite đã được lưu bền vững.")
        return 0

    print("[KẾT LUẬN] LỆCH — API trả thành công nhưng dữ liệu SQLite chưa được lưu đúng!")
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
