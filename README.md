# A101 Helpdesk — Hệ thống Điều phối Sự cố Phòng học A101

Ứng dụng web cục bộ (FastAPI + SQLAlchemy + SQLite + HTML/CSS/JavaScript cùng nguồn) được xây dựng xuyên suốt từ khảo sát mô phỏng, đặc tả yêu cầu, thẩm định, backlog/Gherkin, thiết kế Mermaid & phản biện, hợp đồng API cho tới mã nguồn, kiểm thử tự động, đo kiểm NFR và kiểm thử giao diện trực tiếp.

---

## 1. Cấu trúc kho lưu trữ

```text
a101-helpdesk/
├── spec_assign_job.md             # Hợp đồng API POST /jobs/{job_id}/assign (căn cứ triển khai)
├── features/
│   └── assign_job.feature         # 10 kịch bản Gherkin (đủ 200, 400, 401, 403, 404, 409, tranh chấp)
├── docs/
│   ├── 01-interview.md            # Biên bản khảo sát mô phỏng (dữ kiện nguồn vs. giả định Agent)
│   ├── 02-requirements.md         # Yêu cầu chức năng & phi chức năng (v1.1 sau thẩm định)
│   ├── 03-audit.md                # Thẩm định 7 tiêu chí & 3 rủi ro lớn nhất
│   ├── 04-backlog.md              # 4 Epic & 4 User Story thuộc Epic "Vòng đời phiếu sự cố"
│   ├── 05-design.md               # Thiết kế kiến trúc, nhúng 3 sơ đồ Mermaid & phản biện SOLID
│   ├── 06-review.md               # Bằng chứng khởi động, luồng đúng/sai, đo NFR & review mã
│   ├── 07-traceability.md         # Ma trận truy vết Yêu cầu -> Story -> Gherkin -> Sơ đồ -> Mã -> Bằng chứng
│   └── diagrams/
│       ├── use-case.mmd
│       ├── classes.mmd
│       └── assign.mmd
├── src/
│   ├── config.py                  # Đọc cấu hình bất biến từ môi trường (.env)
│   ├── main.py                    # App factory create_app(), DI trên app.state, chặn 422 -> 400
│   ├── domain/repair_job.py       # Dataclasses miền, Enum và DomainError
│   ├── db/                        # SQLite WAL + BEGIN IMMEDIATE, ORM models, CLI seed/reset
│   ├── auth/security.py           # Mật khẩu băm PBKDF2-SHA256 & JWT (HS256)
│   ├── repository/                # JobRepository (trừu tượng + SQLAlchemy) & NotificationRepository
│   ├── notification/
│   │   ├── dispatcher.py          # NotificationDispatcher, ChannelNotificationDispatcher & InAppNotificationDispatcher
│   │   ├── strategy.py            # NotificationStrategy, InAppNotificationStrategy, EmailNotificationStrategy
│   │   └── factory.py             # NotificationStrategyFactory & get_notification_strategy (OCP/DIP)
│   ├── service/job_service.py     # AssignJobService.assign (phụ thuộc NotificationDispatcher) & JobManagementService
│   ├── api/                       # Routers (/auth, /users, /jobs, /technicians, /notifications, /notifications/emails)
│   └── static/                    # Giao diện web cùng nguồn (kèm cài đặt notification_channel in_app/email)
├── docs/seminar/                  # Bộ tài liệu & bản trình chiếu Seminar 5 thành viên đã thống nhất (40 phút)
├── docs/tutorial7/runs/           # Hồ sơ, log kiểm thử, đánh giá, lỗi mô phỏng & báo cáo ngoại tuyến Tutorial 7
├── scripts/
│   ├── verify_nfrs.py             # Kịch bản đo kiểm 3 chỉ tiêu NFR trên máy chủ Uvicorn thật
│   └── repro_assign_persistence.py # Đối chiếu phản hồi API với dữ liệu SQLite đọc từ kết nối mới
├── simulated_bug_no_commit.patch  # Patch bật/tắt lỗi mô phỏng thiếu COMMIT (chỉ dùng trên bản sao riêng)
├── tests/                         # Bộ 46 kiểm thử thống nhất (đơn vị, Router, hợp đồng, bền vững DB, đa kênh, NFR)
├── scripts/verify_nfrs.py         # Kịch bản đo kiểm 3 chỉ tiêu NFR trên máy chủ Uvicorn thật
├── pyproject.toml                 # Khai báo phụ thuộc & cấu hình pytest/ruff/coverage
├── uv.lock                        # Tệp khóa phiên bản phụ thuộc
├── .env.example                   # Mẫu biến môi trường (không chứa bí mật thật)
└── .pre-commit-config.yaml        # Cấu hình hook pre-commit (ruff + kiểm tra cơ bản)
```

---

## 2. Hướng dẫn cài đặt và chạy từ thư mục sạch (Windows PowerShell)

Yêu cầu cài sẵn [`uv`](https://docs.astral.sh/uv/) (đã kiểm chứng với `uv 0.12.2` và Python `3.12.13`).

```powershell
# 1. Di chuyển vào thư mục dự án
cd d:\Tuto6_7\a101-helpdesk

# 2. Tạo tệp cấu hình cục bộ từ mẫu (có thể đổi JWT_SECRET_KEY nếu muốn)
Copy-Item .env.example .env

# 3. Cài đặt môi trường Python 3.12 và toàn bộ phụ thuộc theo uv.lock
uv sync --python 3.12 --python-preference only-managed

# 4. Khởi tạo cơ sở dữ liệu demo SQLite và nạp dữ liệu mẫu (idempotent — chạy lại không trùng)
.\.venv\Scripts\python.exe -m src.db.seed init
.\.venv\Scripts\python.exe -m src.db.seed seed

# 5. Khởi chạy máy chủ demo cục bộ
.\.venv\Scripts\uvicorn.exe src.main:create_app --factory --host 127.0.0.1 --port 8000
```

> **Cách dừng máy chủ:** Nhấn `Ctrl + C` trong cửa sổ terminal đang chạy Uvicorn.

### Đặt lại dữ liệu mẫu (lệnh riêng có xác nhận)

```powershell
# Xác nhận tương tác (yêu cầu gõ RESET)
.\.venv\Scripts\python.exe -m src.db.seed reset

# Hoặc xác nhận tường minh bằng cờ dành cho tự động hóa
.\.venv\Scripts\python.exe -m src.db.seed reset --yes-reset-demo-data
```

---

## 3. Địa chỉ URL & Tài khoản dùng thử

- **Giao diện ứng dụng:** http://127.0.0.1:8000/
- **Tài liệu OpenAPI (Swagger UI):** http://127.0.0.1:8000/docs
- **Kiểm tra trạng thái máy chủ:** http://127.0.0.1:8000/health

Ứng dụng **chỉ tạo tài khoản cho 2 vai người dùng thật** (không tạo tài khoản BA, Kiến trúc sư hay QA). Mật khẩu mặc định của tất cả tài khoản mẫu (đọc từ `DEMO_DEFAULT_PASSWORD` trong `.env`): **`DemoPassword123!`**

| Vai trò | Họ tên | Email đăng nhập | Trạng thái kỹ thuật viên |
| --- | --- | --- | --- |
| Điều phối viên (`coordinator`) | Nguyễn Minh | `coord1@example.test` | — |
| Điều phối viên (`coordinator`) | Trần Lan | `coord2@example.test` | — |
| Kỹ thuật viên (`technician`) | Lê An | `an@example.test` | `AVAILABLE` |
| Kỹ thuật viên (`technician`) | Phạm Chi | `chi@example.test` | `AVAILABLE` |
| Kỹ thuật viên (`technician`) | Hoàng Bình | `binh@example.test` | `BUSY` |

### Dữ liệu phiếu mẫu ban đầu
- `11111111-1111-4111-8111-111111111111` — Phòng **A101**: *"Máy chiếu phòng A101 mất tín hiệu"* (`high`, `unassigned`)
- `22222222-2222-4222-8222-222222222222` — Phòng **B204**: *"Micro không dây phòng B204 bị rè"* (`medium`, `unassigned`)
- `33333333-3333-4333-8333-333333333333` — Phòng **C302**: *"Điều hòa phòng C302 không mát"* (`low`, `assigned` cho `chi@example.test`, kèm 1 thông báo trong hộp thư của Chi)

---

## 4. Chạy kiểm thử, kiểm tra mã nguồn và đo kiểm NFR

```powershell
# Chạy toàn bộ 46 kiểm thử thống nhất (Tutorial 6 + Tutorial 7)
.\.venv\Scripts\pytest.exe tests -v

# Đo độ phủ dòng + nhánh toàn bộ dự án (bỏ NFR-01 khỏi lần đo --cov để tránh overhead tracing)
.\.venv\Scripts\pytest.exe tests --ignore=tests/test_nfr_verification.py --cov=src --cov-branch --cov-report=term-missing -v

# Đo riêng độ bao phủ dòng & nhánh tầng Service (Người 2)
.\.venv\Scripts\python.exe -m pytest tests/test_unit_service.py -v --cov=src.service --cov-branch --cov-report=term-missing
.\.venv\Scripts\python.exe -m pytest tests/test_job_service.py -v --cov=src.service --cov-branch --cov-report=term-missing

# Kiểm tra chất lượng mã tĩnh bằng ruff
.\.venv\Scripts\ruff.exe check src tests scripts

# Chạy kịch bản đo kiểm 3 chỉ tiêu NFR trên máy chủ HTTP Uvicorn thật (cổng tạm 8765)
.\.venv\Scripts\python.exe scripts\verify_nfrs.py
```

---

## 5. Phạm vi, Giới hạn đã biết & Định hướng Tutorial 7

- **Đã triển khai (Tutorial 6 + Tutorial 7 thống nhất 5 thành viên):** Đăng nhập JWT cục bộ + RBAC phía máy chủ, tạo phiếu sự cố, xem & lọc danh sách phiếu theo vai trò, phân công nguyên tử chống giao trùng (`BEGIN IMMEDIATE` + conditional `UPDATE`), **chọn kênh nhận thông báo cá nhân `notification_channel` (`in_app` hoặc `email` cục bộ thử nghiệm, tài khoản cũ `NULL` mặc định `in_app`) theo kiến trúc `AssignJobService → ChannelNotificationDispatcher → NotificationStrategyFactory → NotificationStrategy`**, hộp thư thông báo nội bộ & hộp thư email cục bộ chống trùng theo `event_key`, migration tự động giữ nguyên dữ liệu cũ, giao diện tự tải lại dữ liệu khi gặp `409` và hiển thị hướng dẫn thử lại khi mất mạng.
- **Chưa triển khai (Phạm vi phát triển sau theo Phần 7):**
  - **Xem ngoại tuyến danh sách phiếu đã đồng bộ** (`FR-08`) — chưa dùng Service Worker / IndexedDB; bản đầu hiển thị hướng dẫn thử lại khi mất kết nối.
  - **Báo cáo tổng hợp cuối ngày** (`FR-09`) — để giai đoạn sau.
  - **Không mở rộng sang** quản lý lịch học, kho thiết bị hay ứng dụng di động gốc.
- **Giới hạn kỹ thuật cần lưu ý:**
  - Thông báo nội bộ chạy bằng `FastAPI BackgroundTasks` trong cùng tiến trình sau khi giao dịch SQLite `COMMIT`. Nếu tiến trình dừng đột ngột trước khi tác vụ nền hoàn tất, thông báo có thể bị mất (**không khẳng định bảo đảm giao tin** khi chưa có cơ chế Transactional Outbox/hàng đợi phục hồi).
  - Không gửi Email, SMS hay Push thật ra Internet trong bản demo này; kênh `EMAIL` ghi vào bảng `email_outbox` cục bộ trong SQLite (truy vấn qua `GET /notifications/emails`), và kiến trúc **Strategy + Factory** (`src/notification/strategy.py`, `src/notification/factory.py`) cho phép thêm kênh thứ ba mà không cần sửa `AssignJobService`.
  - Các ngưỡng `NFR-01/02/03` là **giả định thiết kế** được đo trên máy demo cục bộ (Windows 11, Ryzen 5 6600H, 15.19 GB RAM); tự thẩm định và kiểm thử mô phỏng không thay thế phê duyệt từ người dùng thật.

---

## 6. Bảng tổng hợp trạng thái nghiệm thu hạng mục

| Hạng mục | Trạng thái | Ghi chú / Bằng chứng |
| --- | --- | --- |
| Hoạt động 1: Khảo sát, Yêu cầu v1.1, Thẩm định, Backlog & Gherkin | **Đạt** | `docs/01-interview.md`, `02-requirements.md`, `03-audit.md`, `04-backlog.md`, `features/assign_job.feature` |
| Hoạt động 2: 3 sơ đồ Mermaid (`use-case`, `classes`, `assign`) & Phản biện thiết kế | **Đạt** | `docs/diagrams/*.mmd`, `docs/05-design.md` |
| Kiểm tra cú pháp Mermaid bằng CLI `mmdc` | **Chưa chạy** | Máy không cài sẵn `mmdc`; đã rà soát cú pháp thủ công bằng mắt |
| Hoạt động 3: Hợp đồng `spec_assign_job.md` & mã nguồn 4 lớp + UI cùng nguồn | **Đạt** | `spec_assign_job.md`, `src/` (đủ cấu trúc bắt buộc Phần 15) |
| CLI khởi tạo DB, seed idempotent & reset có xác nhận | **Đạt** | `src/db/seed.py` — xác minh chạy `seed` 2 lần tạo 0 bản sao (`docs/06-review.md` §1) |
| Kiểm thử tự động (`pytest` + `pytest-cov`) & Lint (`ruff`) | **Đạt** | `18/18 passed`, độ phủ **`93%`**, `ruff` 0 lỗi (`docs/06-review.md` §5.3) |
| Kiểm thử giao diện đầu-cuối trên trình duyệt thật (`http://127.0.0.1:8000`) | **Đạt** | `7/7` bước đạt: `409` Bình, `200` An, `reload` bền vững, hộp thư An, cô lập Chi (`docs/06-review.md` §2) |
| Đo kiểm NFR-01 (Hiệu năng `p95 <= 500 ms` / 100 phiếu / c=5) | **Đạt** | Đo thực tế: **`p95 = 83.60 ms`** (`docs/06-review.md` §4) |
| Đo kiểm NFR-02 (Toàn vẹn 10 cặp tranh chấp đồng thời) | **Đạt** | Đo thực tế: **`10/10` cặp** (`docs/06-review.md` §4) |
| Đo kiểm NFR-03 (Độ trễ thông báo `>= 19/20` trong `<= 5s`) | **Đạt** | Đo thực tế: **`20/20` đạt, `p95 = 45.23 ms`** (`docs/06-review.md` §4) |
| Truy vết (`docs/07-traceability.md`), Review (`docs/06-review.md`) & Xuất ZIP sạch | **Đạt** | Đầy đủ liên kết 2 chiều và tệp `a101-helpdesk-clean.zip` loại trừ `.venv`, `.env`, `*.db`, cache |
| Tính năng phạm vi tương lai (`FR-08` xem ngoại tuyến, `FR-09` báo cáo cuối ngày) | **Chưa chạy** | Cố ý đưa vào phạm vi phát triển sau theo Phần 7 |
| Chạy `pre-commit run --all-files` trong môi trường offline | **Chưa chạy** | Đã cung cấp `.pre-commit-config.yaml` chuẩn và cài gói `pre-commit`; đã chạy trực tiếp `ruff check` đạt 0 lỗi |
| **Tutorial 7 — Hoạt động 1:** Sinh test Service/Router, đánh giá 4 tiêu chí & đo độ phủ | **Đạt** | `tests/test_job_service.py` (6 ca), `tests/test_job_router.py` (8 ca), `RUN/01-first/`, `RUN/02-review.md` (`job_service.py` 62%, chừa 8 ca biên cho sinh viên) |
| **Tutorial 7 — Hoạt động 2a:** Kiểm chứng bền vững DB & tái hiện/sửa Lỗi mô phỏng | **Đạt** | `tests/test_assign_persistence_integration.py` (2 ca), `scripts/repro_assign_persistence.py`, `simulated_bug_no_commit.patch` (kiểm chứng trên bản sao tạm: 9/9 unit test pass, persistence test fail, revert sạch) |
| **Tutorial 7 — Hoạt động 2b:** Mở rộng kênh `in_app`/`email` (Strategy + Factory), Migration & Hồi quy | **Đạt** | `src/notification/strategy.py`, `factory.py`, `dispatcher.py`, `tests/test_notification_channels.py` (12 ca); hồi quy **`46/46 passed`**, branch+line coverage **`91%`**, `ruff` 0 lỗi; bộ Seminar 5 người tại `docs/seminar/` |
| **Tutorial 7 — Kiểm thử trình duyệt trực tiếp thẻ chọn kênh UI mới** | **Chưa chạy** | Giao diện thẻ chọn kênh & hộp thư email cục bộ đã hoàn thiện ở `src/static/index.html` & `app.js`; đã xác minh đầy đủ qua API + SQLite thật (`TestClient`), chưa chạy phiên trình duyệt riêng cho phần UI mới |
