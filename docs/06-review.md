# 06 — Bằng chứng Kiểm thử, Đo kiểm NFR & Review Mã nguồn (`docs/06-review.md`)

> **Vai thực hiện:** QA & Người Review độc lập.  
> **Môi trường kiểm chứng thực tế:**
> - **Hệ điều hành:** Windows 11 (`win32`, `10.0.26300`, `x64`)
> - **CPU:** AMD Ryzen 5 6600H with Radeon Graphics (12 luồng xử lý logic)
> - **RAM:** 15.19 GB
> - **Python / Công cụ:** CPython `3.12.13` (quản lý bởi `uv 0.12.2`), FastAPI `0.168.1`, SQLAlchemy `2.1.10`, PyJWT `2.15.1`, pytest `8.4.2`, pytest-cov `6.3.0`, ruff `0.17.7`, SQLite (chế độ WAL).

---

## 1. Bằng chứng Khởi động (Cài đặt, DB, Seed, Server & Trình duyệt)

| Bước | Lệnh thực thi | Kết quả mong đợi | Kết quả thực tế quan sát | Trạng thái |
| --- | --- | --- | --- | --- |
| Cài phụ thuộc | `uv --directory d:\Tuto6_7\a101-helpdesk sync --python 3.12 --python-preference only-managed` | Tạo `.venv` Python 3.12, cài đủ gói, sinh `uv.lock`. | `Using CPython 3.12.13`, `Installed 40 packages`, exit code `0`. | **Đạt** |
| Cấu hình môi trường | `Copy-Item .env.example .env -Force` | Có tệp `.env` cục bộ (nằm trong `.gitignore`). | Tạo `.env` thành công, không commit vào Git. | **Đạt** |
| Khởi tạo DB | `.\.venv\Scripts\python.exe -m src.db.seed init` | Tạo bảng `users`, `repair_jobs`, `notifications` tại `a101_demo.db`. | `[OK] Đã khởi tạo database tại: sqlite:///./a101_demo.db` | **Đạt** |
| Nạp mẫu lần 1 | `.\.venv\Scripts\python.exe -m src.db.seed seed` | Thêm 5 user (2 điều phối viên, 3 KTV), 3 phiếu, 1 thông báo Chi. | `thêm mới 5 người dùng, 3 phiếu, 1 thông báo.` | **Đạt** |
| Nạp mẫu lần 2 (idempotent) | `.\.venv\Scripts\python.exe -m src.db.seed seed` | Không tạo bản sao nào. | `thêm mới 0 người dùng, 0 phiếu, 0 thông báo.` | **Đạt** |
| Đặt lại mẫu có xác nhận | `.\.venv\Scripts\python.exe -m src.db.seed reset --yes-reset-demo-data` | Xóa sạch và nạp lại đúng 5 user, 3 phiếu, 1 thông báo. | `[OK] Đã đặt lại dữ liệu mẫu tại sqlite:///./a101_demo.db: 5 người dùng, 3 phiếu, 1 thông báo.` | **Đạt** |
| Khởi chạy máy chủ | `.\.venv\Scripts\uvicorn.exe src.main:create_app --factory --host 127.0.0.1 --port 8000` | Lắng nghe trên `http://127.0.0.1:8000`. | `Application startup complete. Uvicorn running on http://127.0.0.1:8000`. | **Đạt** |
| Mở trang & luồng UI thật | Trình duyệt truy cập `http://127.0.0.1:8000/` | Tải trang đăng nhập, chạy đủ 7 bước điều phối viên + kỹ thuật viên. | Đạt `7/7` bước (xác nhận origin `http://127.0.0.1:8000`, `blocked_origins: none`). | **Đạt** |

---

## 2. Bằng chứng Luồng đúng (API + DB kết nối mới + Trình duyệt)

- **Kiểm thử tự động:** `tests/test_assign_job_contract.py::test_happy_path_assign_a101_to_an_and_isolation` → **PASSED**.
- **Kiểm thử trực tiếp trên trình duyệt (`http://127.0.0.1:8000/`):**
  1. Đăng nhập điều phối viên 1 (`coord1@example.test`) → thấy 3 phiếu mẫu, trong đó `"Máy chiếu phòng A101 mất tín hiệu"` (`11111111-1111-4111-8111-111111111111`) đang ở trạng thái `Chưa phân công`.
  2. Chọn phiếu A101, chọn `Lê An (an@example.test) [AVAILABLE - Sẵn sàng]`, bấm **"Giao phiếu cho kỹ thuật viên"** → `POST /jobs/11111111-1111-4111-8111-111111111111/assign` trả HTTP `200` với `{"job_id":"11111111-1111-4111-8111-111111111111","assignee_email":"an@example.test","status":"assigned"}`. Trạng thái trên UI chuyển sang `Đã phân công`, người nhận `an@example.test`.
  3. **Tải lại toàn bộ trang (`page.reload()`):** Phiên đăng nhập giữ nguyên và phiếu A101 vẫn hiển thị `Đã phân công` / `an@example.test`.
  4. **Đọc lại từ kết nối SQLite hoàn toàn mới** (trong `test_happy_path_assign_a101_to_an_and_isolation` qua `_read_job_fresh_connection`): `status == "assigned"`, `assignee_email == "an@example.test"`.
  5. **Phiên của kỹ thuật viên An (`an@example.test`):** Danh sách phiếu hiển thị đúng 1 phiếu A101 (không thấy C302); hộp thư cá nhân hiển thị đúng 1 thông báo mới cho A101 (`Bạn vừa được phân công xử lý sự cố phòng A101: "Máy chiếu phòng A101 mất tín hiệu" (mức ưu tiên: high).`); các khung tạo phiếu và phân công bị ẩn.
  6. **Phiên của kỹ thuật viên Chi (`chi@example.test`):** Chỉ thấy phiếu C302 và thông báo C302; hoàn toàn **không thấy** phiếu A101 lẫn thông báo A101.

---

## 3. Bằng chứng Luồng sai (Mỗi ca dùng phiếu mới, kiểm tra DB & thông báo trước/sau)

Toàn bộ các ca lỗi trong Phần 14 đều được chạy qua `.\.venv\Scripts\pytest.exe tests/test_assign_job_contract.py -v` (và ca `409 TECH_UNAVAILABLE` được kiểm tra bổ sung trực tiếp trên trình duyệt):

| Ca kiểm thử & Phiếu dùng | Lệnh / Yêu cầu | Kết quả mong đợi | Kết quả thật quan sát | Dữ liệu DB & Thông báo trước → sau |
| --- | --- | --- | --- | --- |
| **400 Thiếu trường / Email sai** (phiếu mới `D101`) | `POST /jobs/{D101}/assign` với `{}` và `{"assignee_email":"khong-phai-email"}` | HTTP `400` (`INVALID_REQUEST`), **không trả `422`**. | HTTP `400`, `code="INVALID_REQUEST"`. | `unassigned` (`assignee=None`) → giữ nguyên; số thông báo không đổi. |
| **400 UUID sai định dạng** | `POST /jobs/not-a-valid-uuid/assign` với `{"assignee_email":"an@example.test"}` | HTTP `400` (`INVALID_JOB_ID`), **không trả `422`**. | HTTP `400`, `code="INVALID_JOB_ID"`. | DB & thông báo không đổi. |
| **401 Thiếu / Sai / Hết hạn JWT** (phiếu mới `D102`) | `POST /jobs/{D102}/assign` thiếu header, token giả, token quá hạn | HTTP `401` (`UNAUTHORIZED`). | Cả 3 lần đều trả HTTP `401`, `code="UNAUTHORIZED"`. | `unassigned` → giữ nguyên; số thông báo không đổi. |
| **403 Kỹ thuật viên tự giao & tạo phiếu** (phiếu mới `D103`) | An gọi thẳng `POST /jobs/{D103}/assign`, `POST /jobs`, `GET /technicians` | HTTP `403` (`FORBIDDEN`). | Cả 3 endpoint đều trả HTTP `403`, `code="FORBIDDEN"`. | `unassigned` → giữ nguyên; số thông báo không đổi. |
| **404 UUID hợp lệ không tồn tại** | `POST /jobs/99999999-9999-4999-8999-999999999999/assign` | HTTP `404` (`JOB_NOT_FOUND`). | HTTP `404`, `code="JOB_NOT_FOUND"`. | Không phát sinh bản ghi hay thông báo mới. |
| **409 Email không phải kỹ thuật viên** (phiếu mới `D104`) | `POST /jobs/{D104}/assign` với `coord1@example.test` và `nobody@example.test` | HTTP `409` (`ASSIGNEE_NOT_TECHNICIAN`). | Cả 2 lần trả HTTP `409`, `code="ASSIGNEE_NOT_TECHNICIAN"`. | `unassigned` → giữ nguyên; số thông báo không đổi. |
| **409 Kỹ thuật viên đang bận** (phiếu mới `D105` + kiểm thử UI trên A101) | `POST /jobs/{job_id}/assign` với `binh@example.test` (`BUSY`) | HTTP `409`, `{"code":"TECH_UNAVAILABLE","message":"Kỹ thuật viên đang bận"}`; UI tự tải lại danh sách. | Khớp tuyệt đối JSON API & trên trình duyệt hiện banner `[TECH_UNAVAILABLE] Kỹ thuật viên đang bận. Hệ thống đã tự tải lại dữ liệu mới nhất...`. | `unassigned` → giữ nguyên; hộp thư Bình trống (`[]`), tổng thông báo không đổi. |
| **409 Phiếu đã được giao** (phiếu `C302` đã giao Chi) | `POST /jobs/33333333-3333-4333-8333-333333333333/assign` với `an@example.test` | HTTP `409` (`JOB_ALREADY_ASSIGNED`). | HTTP `409`, `code="JOB_ALREADY_ASSIGNED"`. | `C302` giữ nguyên `assigned` / `chi@example.test`; không có thông báo mới. |

---

## 4. Bằng chứng Đo kiểm 3 Chỉ tiêu Phi chức năng (Giả định thiết kế — Phần 8)

Chạy bằng kịch bản độc lập trên máy chủ HTTP Uvicorn thật (`127.0.0.1:8765`):  
`.\.venv\Scripts\python.exe scripts\verify_nfrs.py`

| Chỉ tiêu | Điều kiện đo thực tế | Ngưỡng mục tiêu | Kết quả đo thật | Trạng thái |
| --- | --- | --- | --- | --- |
| **NFR-01 (Hiệu năng đọc danh sách)** | 100 phiếu trong SQLite (WAL), warm-up 10 lần, đo 100 lượt `GET /jobs` ở mức 5 luồng đồng thời qua HTTP thật. | `p95 <= 500 ms` | `p50 = 61.86 ms`, **`p95 = 83.60 ms`**, `max = 95.38 ms` | **Đạt** |
| **NFR-02 (Toàn vẹn tranh chấp đồng thời)** | 10 lần thử liên tiếp trên 10 phiếu mới; mỗi lần 2 điều phối viên gọi đồng thời (`threading.Barrier(2)`). | `10/10` cặp `{200, 409}`, 1 phân công + 1 thông báo mỗi cặp. | **`10/10` cặp đạt** (đọc kiểm chứng DB qua kết nối mới). | **Đạt** |
| **NFR-03 (Độ trễ thông báo)** | 20 lần giao hợp lệ trên 20 phiếu mới; đo thời gian từ lúc nhận HTTP `200` đến khi `GET /notifications` của An trả về thông báo. | `>= 19/20` trong `<= 5000 ms` | **`20/20` đạt** (`p50 = 26.71 ms`, **`p95 = 45.23 ms`**, `max = 47.14 ms`). | **Đạt** |

---

## 5. Kết quả Review Mã nguồn, Các lỗi phát hiện & Sửa tối thiểu

### 5.1. Checklist rà soát 6 hạng mục (Phần 17)

| Hạng mục review | Kết quả rà soát |
| --- | --- |
| **Ngoại lệ (Exceptions)** | Toàn bộ lỗi nghiệp vụ kế thừa `DomainError` và được `src/main.py` ánh xạ nhất quán sang `{"code", "message"}`. `RequestValidationError` được chặn và chuyển từ `422` sang `400` (`INVALID_JOB_ID` / `INVALID_REQUEST`). Không nuốt ngoại lệ im lặng. |
| **Kiểu dữ liệu (Type Hints & Validation)** | Type hints đầy đủ (`from __future__ import annotations`, dataclass bất biến, StrEnum, `UUID`). Email validator dùng regex chuẩn hỗ trợ miền thử nghiệm `.test`; các trường bắt buộc được `.strip()` và từ chối chuỗi rỗng. |
| **Tiêm phụ thuộc (DI)** | Toàn bộ repository, dispatcher, service và config được tạo trong `create_app(config)` và cung cấp qua `app.state` + `Annotated[..., Depends(...)]` trong `src/api/dependencies.py`. |
| **Tác vụ nền (BackgroundTasks)** | `AssignJobService.assign` chỉ gọi `schedule_task` sau khi `assign_job_atomic` đã `COMMIT`. `InAppNotificationDispatcher` dùng `SQLAlchemyNotificationRepository` mở phiên DB độc lập và chống trùng bằng `UNIQUE(event_key)`. Giới hạn khi tiến trình dừng đã được ghi rõ. |
| **Mã HTTP** | Khớp đầy đủ hợp đồng `spec_assign_job.md`: `200`, `201`, `400` (không trả `422`), `401`, `403`, `404`, `409` với các mã lỗi phân biệt rõ. |
| **Trạng thái toàn cục** | Không có biến toàn cục có thể thay đổi ở cấp mô-đun (`STATIC_DIR`, `EMAIL_REGEX`, `PBKDF2_ITERATIONS` và UUID mẫu đều là hằng bất biến). |

### 5.2. Các lỗi thật phát hiện trong quá trình kiểm tra, sửa tối thiểu và chạy lại

| # | Vị trí sai | Mô tả lỗi thật gặp phải | Sửa tối thiểu đã áp dụng | Kết quả chạy lại |
| --- | --- | --- | --- | --- |
| **R-01** | `src/db/seed.py` (`seed_demo_data`) | Khi bật `PRAGMA foreign_keys=ON`, thêm `UserModel`, `RepairJobModel` và `NotificationModel` trong cùng một lượt `commit()` không `flush()` khiến SQLAlchemy ghi `notifications` trước `repair_jobs`, gây `IntegrityError: FOREIGN KEY constraint failed`. | Thêm `session.flush()` ngay sau vòng lặp nạp `users` và sau vòng lặp nạp `repair_jobs` trước khi thêm `NotificationModel`. | Toàn bộ fixture `seed_demo_data` và CLI `seed`/`reset` chạy sạch, không còn lỗi FK. |
| **R-02** | `src/db/database.py` & `src/repository/job_repository.py` (`assign_job_atomic`) | Gọi trực tiếp `conn.exec_driver_sql("BEGIN IMMEDIATE")` trong khi hook `begin` của SQLAlchemy 2.1 đã mở giao dịch `BEGIN`, gây `sqlite3.OperationalError: cannot start a transaction within a transaction`. | Đọc cờ `conn.get_execution_options().get("sqlite_begin_immediate")` ngay trong hook `begin` của `src/db/database.py`, và dùng `with self._engine.connect().execution_options(sqlite_begin_immediate=True) as conn: with conn.begin():` trong `assign_job_atomic`. | `18/18` pytest đạt, trong đó `NFR-02` (`10/10` cặp đồng thời) đạt tuyệt đối. |
| **R-03** | `src/api/*.py`, `src/notification/dispatcher.py`, `src/repository/job_repository.py`, `tests/test_nfr_verification.py`, `scripts/verify_nfrs.py` | `ruff check` phát hiện 28 cảnh báo: `B008` (`Depends`/`Query` ở giá trị mặc định), `B023` (biến vòng lặp không gắn mặc định trong closure tranh chấp), và `E501` (dòng > 100 ký tự). | Chuyển toàn bộ FastAPI dependencies sang kiểu `Annotated[..., Depends(...)]` / `Annotated[..., Query(...)]`, gắn tham số mặc định cho closure tranh chấp và xuống dòng chuẩn <= 100 ký tự. | `ruff check src tests scripts` → `All checks passed!` (0 lỗi). |

### 5.3. Tổng hợp kết quả kiểm thử tự động lần chạy cuối

- **Lệnh:** `.\.venv\Scripts\pytest.exe tests --cov=src --cov-report=term-missing -v`
- **Kết quả:** **`18 passed, 0 failed` trong `17.34s`**, độ phủ mã nguồn **`93%`** (`src/main.py`: 100%, `src/api/job_router.py`: 100%, `src/api/auth_router.py`: 100%, `src/api/notification_router.py`: 100%, `src/db/database.py`: 100%, `src/db/models.py`: 100%, `src/notification/dispatcher.py`: 100%, `src/service/job_service.py`: 98%, `src/repository/job_repository.py`: 97%).
- **Lưu ý cảnh báo phụ thuộc:** `StarletteDeprecationWarning` từ gói `fastapi/testclient.py` (liên quan đến `httpx` vs `httpx2` trong Starlette `1.10.0`), không ảnh hưởng hành vi ứng dụng.
