# 00 — Mốc Ban Đầu & Tiếp Nhận Đầu Vào Tutorial 6 (`00-baseline.md`)

> **Vai thực hiện:** BA và điều phối viên (nhận định mô phỏng được đánh dấu rõ `[Mô phỏng]`).  
> **Thời điểm lập mốc:** 2026-12-18 15:40 (UTC+7)  
> **Thư mục báo cáo lần chạy (`RUN`):** `docs/tutorial7/runs/20261218-1540/`

---

## 1. Xác định dự án & Trạng thái Git ban đầu

- **Thư mục dự án thực tế:** `D:\Tuto6_7\a101-helpdesk` (phát hiện từ thư mục cha `D:\Tuto6_7` qua `spec_assign_job.md`, `features/assign_job.feature`, `src/` và `pyproject.toml`; chỉ có một bản repo làm việc duy nhất, tệp `a101-helpdesk-clean.zip` là bản nén lưu trữ từ Tutorial 6).
- **Nhánh Git & Commit mốc:** `main` (`main...origin/main`) — commit `09ec1fa29a498ef71fd090e9a478f77207fd3d92` (*"Implement A101 Helpdesk (Tutorial 6: discovery to verified app)"*).
- **Trạng thái làm việc ban đầu:** Cây làm việc sạch (`git status -sb` chỉ báo `## main...origin/main` trước khi tạo `docs/tutorial7/`). Không reset, không xóa dữ liệu người dùng (`a101_demo.db`), không tự push.
- **Môi trường & Phiên bản công cụ:**
  - OS: Windows (`win32`)
  - Python: `3.12.13` (`.venv` quản lý bởi `uv`)
  - FastAPI: `0.168.1`, SQLAlchemy: `2.1.10`, PyJWT: `2.15.1`
  - pytest: `8.4.2`, pytest-cov: `6.3.0`, ruff: `0.17.7`
- **Bản chụp sơ đồ ban đầu (phục vụ đối chiếu mục 15):**
  - `RUN/diagrams-before/use-case.mmd`
  - `RUN/diagrams-before/classes.mmd`
  - `RUN/diagrams-before/assign.mmd`

---

## 2. Ánh xạ hồ sơ đầu vào & Mã nguồn thật

| Đầu vào dự kiến (Tutorial 7) | Đường dẫn thực tế trong repo | Thành phần / Nội dung đã đối chiếu |
| --- | --- | --- |
| `spec_assign_job.md` & `features/assign_job.feature` | `spec_assign_job.md`, `features/assign_job.feature` | Hợp đồng `POST /jobs/{job_id}/assign`, 10 kịch bản Gherkin (`200`, `400`, `401`, `403`, `404`, `409` x3, tranh chấp đồng thời). |
| `docs/02-requirements.md` & `docs/04-backlog.md` | `docs/02-requirements.md`, `docs/04-backlog.md` | Yêu cầu `FR-01..FR-09`, `NFR-01..NFR-04` (v1.1); 4 Epic (`EP-01..EP-04`), User Story `US-01..US-08`. |
| `docs/05-design.md`, `docs/06-review.md`, `docs/07-traceability.md` | Đúng đường dẫn | 3 sơ đồ Mermaid, phân lớp 4 tầng, 3 lỗi R-01..R-03 đã xử lý ở Tutorial 6, ma trận truy vết 2 chiều. |
| Router & xác thực JWT | `src/api/job_router.py`, `src/api/auth_router.py`, `src/api/notification_router.py`, `src/api/dependencies.py`, `src/auth/security.py`, `src/main.py` | App factory `create_app()`, DI trên `app.state`, chặn `422 -> 400`, Bearer JWT HS256 đối chiếu DB. |
| `AssignJobService.assign` | `src/service/job_service.py` | `AssignJobService.assign(actor, job_id, assignee_email, schedule_task)` và `JobManagementService`. |
| Repository & `update_assignee` | `src/repository/job_repository.py`, `src/repository/notification_repository.py` | Tương đương `update_assignee` là `SQLAlchemyJobRepository.assign_job_atomic(job_id, assignee_email)` dùng `BEGIN IMMEDIATE` + conditional `UPDATE`. |
| Bảng phiếu & hồ sơ KTV | `src/db/models.py`, `src/db/database.py`, `src/db/seed.py` | `users` (chưa có cột `notification_preference`), `repair_jobs`, `notifications` (`UNIQUE event_key`). |
| Tác vụ nền & hộp thư | `src/notification/dispatcher.py`, `src/api/notification_router.py` | `NotificationDispatcher`, `InAppNotificationDispatcher` chạy qua `FastAPI BackgroundTasks`, ghi hộp thư cục bộ SQLite. |
| Bộ test hiện có | `tests/conftest.py`, `tests/test_unit_service.py`, `tests/test_assign_job_contract.py`, `tests/test_nfr_verification.py` | 18 test cũ (3 unit, 12 contract/API, 3 NFR). Chưa có `tests/test_job_service.py` và `tests/test_job_router.py`. |

---

## 3. Quy tắc phân công chốt theo góc nhìn BA & Điều phối viên `[Mô phỏng]`

1. **Người được phép giao:** Chỉ tài khoản đã xác thực JWT có vai trò `coordinator` (`coord1@example.test`, `coord2@example.test`). Kỹ thuật viên (`technician`) bị chặn phía máy chủ với `403 FORBIDDEN`.
2. **Điều kiện thành công (`200 OK`):**
   - `job_id` đúng định dạng UUID và tồn tại trong DB.
   - Phiếu đang ở trạng thái `unassigned` và `assignee_id IS NULL`.
   - `assignee_email` hợp lệ (hỗ trợ miền `.test`), chuẩn hóa chữ thường/trim, thuộc tài khoản `role = 'technician'` có `availability = 'AVAILABLE'` tại thời điểm ghi.
   - Cập nhật nguyên tử đồng thời `status = 'assigned'`, `assignee_id`, `assignee_email`, `updated_at` rồi `COMMIT`.
   - Sau `COMMIT`, lên lịch đúng 1 tác vụ nền gửi thông báo cho đúng kỹ thuật viên nhận việc.
3. **Điều kiện từ chối & Bất biến:**
   - `400 INVALID_JOB_ID` (UUID sai) / `400 INVALID_REQUEST` (thiếu trường, sai JSON, email sai định dạng) — **không bao giờ trả `422`**.
   - `401 UNAUTHORIZED` (thiếu/sai chữ ký/hết hạn JWT hoặc user không khớp DB).
   - `403 FORBIDDEN` (đã xác thực nhưng không phải `coordinator`).
   - `404 JOB_NOT_FOUND` (UUID hợp lệ nhưng không có phiếu).
   - `409 ASSIGNEE_NOT_TECHNICIAN` (email không tồn tại hoặc thuộc `coordinator`).
   - `409 TECH_UNAVAILABLE` (KTV đang `BUSY`, ví dụ `binh@example.test`, message `"Kỹ thuật viên đang bận"`).
   - `409 JOB_ALREADY_ASSIGNED` (phiếu đã giao trước đó hoặc bị tranh chấp đồng thời).
   - **Bất biến:** Mọi ca lỗi đều giữ nguyên DB và không lên lịch/không sinh bất kỳ thông báo mới nào.

---

## 4. Điểm chưa thống nhất giữa đặc tả và mã thật (phát hiện trước khi sửa)

| # | Vị trí đối chiếu | Nội dung trong đặc tả / sơ đồ | Hành vi thực tế trong mã | Đánh giá |
| --- | --- | --- | --- | --- |
| **D-01** | `spec_assign_job.md` §5 vs `src/main.py:93` | Thông điệp chuẩn cho `400 INVALID_REQUEST` ghi `"Dữ liệu yêu cầu phân công không hợp lệ."` | `handle_validation_error` trả `"Dữ liệu yêu cầu không hợp lệ."` (dùng chung cho mọi endpoint). | Chênh lệch nhỏ ở chuỗi `message` (mã HTTP `400` và `code = "INVALID_REQUEST"` khớp hoàn toàn). Test cần kiểm tra `code == "INVALID_REQUEST"` và không nên tự coi chuỗi trong mã là tiêu chí thay thế đặc tả. |
| **D-02** | `docs/diagrams/assign.mmd` vs `spec_assign_job.md` §3 & `src/repository/job_repository.py:214-233` | Sơ đồ `assign.mmd` vẽ bước kiểm tra `ASSIGNEE_NOT_TECHNICIAN` / `TECH_UNAVAILABLE` **trước** nhánh `JOB_ALREADY_ASSIGNED` (`rowcount == 0`). | `spec_assign_job.md` §3 bước 2 và `assign_job_atomic` kiểm tra `already_assigned` **ngay sau** khi tìm thấy phiếu, **trước** khi kiểm tra kỹ thuật viên. | Sơ đồ `assign.mmd` lệch thứ tự kiểm tra so với `spec_assign_job.md` §3 và mã thật; cần đồng bộ khi cập nhật sơ đồ ở mục 15. |
| **D-03** | `docs/05-design.md` §2.2 vs `src/db/database.py:38` | Tài liệu thiết kế ghi `PRAGMA busy_timeout=5000`. | Mã thực tế cấu hình `PRAGMA busy_timeout=10000` (10 giây). | Không gây lỗi chức năng (an toàn hơn khi có nhiều luồng ghi), ghi nhận để tài liệu phản ánh đúng mã. |
| **D-04** | `src/service/job_service.py:88` | `JobManagementService.create_job` có nhánh phòng thủ kiểm tra chuỗi rỗng (`InvalidInputError`). | `CreateJobRequest` (Pydantic) đã chặn chuỗi rỗng ở tầng Router trước nên dòng 88 chưa được phủ bởi test API cũ. | Khoảng trống coverage ở tầng Service khi chưa có unit test trực tiếp cho `JobManagementService`. |

---

## 5. Kết quả chạy kiểm thử & lint ban đầu (trước mọi thay đổi mã)

### 5.1. Lệnh đã chạy
1. `.\.venv\Scripts\pytest.exe tests -v --cov=src --cov-report=term-missing`
2. `.\.venv\Scripts\ruff.exe check src tests scripts`

### 5.2. Kết quả thật
- **pytest:** `18 passed, 0 failed, 0 skipped` trong `25.67s`.
- **Độ bao phủ tổng (`src/`):** `747` câu lệnh, `51` chưa chạy, đạt **`93%`**.
  - Riêng `src/service/job_service.py`: `40` câu lệnh, `1` chưa chạy (dòng `88`), **`98%`**.
  - `src/repository/job_repository.py`: `104` câu lệnh, `3` chưa chạy (dòng `129, 181, 257`), **`97%`**.
  - `src/api/job_router.py`: `26` câu lệnh, `0` chưa chạy, **`100%`**.
  - `src/notification/dispatcher.py`: `17` câu lệnh, `0` chưa chạy, **`100%`**.
- **ruff:** `All checks passed!` (0 lỗi).
- **Cảnh báo có sẵn:** `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.` (từ `fastapi/testclient.py`, không ảnh hưởng nghiệp vụ).
- **Ghi chú kỹ thuật môi trường kiểm thử:** Database demo `a101_demo.db` được giữ nguyên; toàn bộ test chạy trên SQLite tạm cô lập (`tmp_path`) và không kết nối SMTP/dịch vụ gửi tin bên ngoài.
- **Các bước chưa chạy ở mốc ban đầu:** Chưa chạy `scripts/verify_nfrs.py` riêng lẻ và chưa mở trình duyệt trực tiếp ở bước lập mốc (sẽ thực hiện kiểm chứng đầy đủ ở bước hồi quy mục 16).
