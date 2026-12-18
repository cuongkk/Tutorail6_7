# Báo Cáo Tổng Hợp Tutorial 7 — Kiểm Thử & Bảo Trì Hệ Thống A101 Helpdesk

> **Dự án:** `a101-helpdesk` (`D:\Tuto6_7\a101-helpdesk`)  
> **Commit kế thừa (Tutorial 6):** `09ec1fa29a498ef71fd090e9a478f77207fd3d92` (nhánh `main`)  
> **Phiên chạy (`RUN`):** `docs/tutorial7/runs/20261218-1540/` (2026-12-18)  
> **Bản HTML mở ngoại tuyến:** [`BAO_CAO.html`](BAO_CAO.html) • **Phiếu review nhóm:** [`PHIEU_REVIEW.md`](PHIEU_REVIEW.md) • **Kịch bản Người 5:** [`LOI_TRINH_BAY.md`](LOI_TRINH_BAY.md)

---

## Tóm tắt điều hành (Phân biệt 4 trạng thái bằng chứng)

| Phân loại | Nội dung cốt lõi & Bằng chứng trong phiên chạy này |
| --- | --- |
| **1. Kết quả ban đầu (Tutorial 6)** | Repo gốc sạch (`09ec1fa`), **`18/18` test cũ đạt**, độ phủ tổng **`93%`**, `ruff` 0 lỗi; phát hiện 4 điểm chưa thống nhất nhỏ `D-01..D-04` giữa đặc tả/sơ đồ và mã ([`00-baseline.md`](00-baseline.md)). Kiểm chứng DB độc lập xác nhận phiên bản gốc **đã lưu đúng** `status='assigned'` và `assignee_id` ([`03-persistence/persistence-check.md`](03-persistence/persistence-check.md)). |
| **2. Lỗi mô phỏng (chỉ trên bản sao tạm)** | Trên bản sao tạm độc lập (`scratch/a101-sim-bug`, không đưa vào repo gốc), bỏ riêng `status = :new_status` trong câu `UPDATE repair_jobs`. Kết quả: **`6/6` unit test mock vẫn PASS**, chỉ **`test_persistence_integration.py` FAIL** (`API='assigned'` vs `SQLite='unassigned'`). Sau sửa tối thiểu đạt **`30/30`** ([`04-fix/fix-report.md`](04-fix/fix-report.md), [`04-fix/simulated-bug.diff`](04-fix/simulated-bug.diff)). |
| **3. Bản mở rộng (Repo thật)** | Bổ sung tính năng kỹ thuật viên tự chọn kênh nhận thông báo (`IN_APP` mặc định / `EMAIL` cục bộ giả lập), migration tự động bảo toàn DB cũ, kiến trúc **Strategy + Factory** ngoài `AssignJobService` (`src/notification/strategy.py`, `src/notification/factory.py`), API hồ sơ & UI cùng nguồn. Hồi quy cuối: **`41/41 passed`**, coverage tổng **`94%`**, `ruff` **0 lỗi** ([`06-regression/regression-report.md`](06-regression/regression-report.md)). |
| **4. Giới hạn còn lại & Phần dành cho sinh viên** | - Chừa nguyên **8 ca biên (`SV-01..SV-08`)** cho sinh viên tự viết để nâng phủ `job_service.py` từ `62%` lên `>= 90%` ([`02-review.md`](02-review.md), [`PHIEU_REVIEW.md`](PHIEU_REVIEW.md)).<br>- Phần UI chọn kênh mới đã cài đặt hoàn chỉnh ở `src/static/index.html` & `app.js`, nhưng mới kiểm chứng tự động qua API + SQLite (`TestClient`), **chưa chạy phiên trình duyệt tương tác riêng**.<br>- Kênh `EMAIL` là hộp thư giả lập cục bộ (`email_outbox`), không dùng SMTP thật; `BackgroundTasks` chưa có cơ chế outbox worker nếu máy chủ crash sau commit. |

---

## 1. Yêu cầu, Phạm vi kế thừa & Mốc ban đầu (BA & Điều phối viên `[Mô phỏng]`)

- **Bằng chứng:** [`00-baseline.md`](00-baseline.md), bản chụp sơ đồ trước sửa [`diagrams-before/classes.mmd`](diagrams-before/classes.mmd), [`diagrams-before/assign.mmd`](diagrams-before/assign.mmd), [`diagrams-before/use-case.mmd`](diagrams-before/use-case.mmd).
- **Quy tắc nghiệp vụ trọng tâm (`POST /jobs/{job_id}/assign`):** Chỉ `coordinator` có JWT hợp lệ được phân công; phiếu phải đang `unassigned` (`assignee_id IS NULL`); kỹ thuật viên phải tồn tại và `AVAILABLE` tại thời điểm ghi; cập nhật nguyên tử bằng `BEGIN IMMEDIATE` + conditional `UPDATE`; mọi nhánh lỗi (`400` không `422`, `401`, `403`, `404`, `409` x3 mã riêng) giữ nguyên DB và không tạo thông báo.
- **Điểm chưa thống nhất ghi nhận trước khi sửa:**
  - `D-01`: Chuỗi `message` của `400 INVALID_REQUEST` giữa `spec_assign_job.md` và `src/main.py:93`.
  - `D-02`: Thứ tự kiểm tra trong `docs/diagrams/assign.mmd` lệch với `spec_assign_job.md` §3 và `src/repository/job_repository.py` (đã đồng bộ lại sơ đồ ở Mục 15).
  - `D-03`: Tài liệu ghi `busy_timeout=5000` trong khi mã thật đặt `10000`.
  - `D-04`: Nhánh phòng thủ chuỗi rỗng ở `JobManagementService.create_job` (`job_service.py:88`) chưa được phủ bởi test cũ.

---

## 2. Bộ kiểm thử AI tạo lần đầu (QA tự động hóa `[Mô phỏng]`)

- **Bằng chứng lưu nguyên trạng (không thu thập trùng bởi pytest):** [`01-first/test_plan.md`](01-first/test_plan.md), [`01-first/test_job_service.py.txt`](01-first/test_job_service.py.txt), [`01-first/test_job_router.py.txt`](01-first/test_job_router.py.txt), [`01-first/pytest-first-run.log`](01-first/pytest-first-run.log).
- **Tách tầng rõ ràng:**
  - `tests/test_job_service.py` (6 ca): Dùng fixture cô lập và `MagicMock(spec=JobRepository)` + `MagicMock(spec=NotificationDispatcher)` để kiểm tra ngoại lệ nghiệp vụ (`ForbiddenError`, `JobNotFoundError`, `AssigneeNotTechnicianError`, `TechnicianUnavailableError`, `JobAlreadyAssignedError`) và đúng 1 lần lên lịch tác vụ nền khi thành công.
  - `tests/test_job_router.py` (8 ca): Dùng `TestClient` kết hợp `MagicMock(spec=AssignJobService)` để kiểm tra ánh xạ mã HTTP (`200`, `400` chặn `422`, `401`, `403`, `404`, `409` 3 mã riêng) độc lập với SQLite.
- **Kết quả chạy bản đầu:** `6 passed` (`test_job_service.py`, `0.82s`) và `8 passed` (`test_job_router.py`, `2.23s`).

---

## 3. Đánh giá chất lượng & 4. Đo độ bao phủ trước–sau (Người đánh giá test `[Mô phỏng]`)

- **Bằng chứng:** [`02-review.md`](02-review.md).
- **Cải tiến assertion đã thực hiện trên 6 ca Service & 8 ca Router sẵn có:**
  1. Khóa chặt **thứ tự thực thi** `["repo.assign_job_atomic", "schedule_task"]` để chặn lỗi lên lịch thông báo trước khi ghi DB.
  2. Khẳng định `dispatch_assignment` / `strategy.send` **chưa bị gọi đồng bộ** trước khi tác vụ nền chạy.
  3. Kiểm tra đầy đủ `result == assigned_job`, `assignee_id`, `exc_info.value.status_code`, và tham số truyền xuống `job_repo` ở mọi nhánh lỗi; tại Router kiểm tra `actor`, `job_id`, email đã chuẩn hóa chữ thường và `message` khác rỗng.
  4. Xác minh tính độc lập khi chạy đảo ngược thứ tự (`4/4 passed`).

| Lần đo (`pytest tests/test_job_service.py -v --cov=src.service --cov-report=term-missing`) | Số ca đạt | Câu lệnh (`job_service.py`) | Chưa chạy | Dòng thiếu | Tỷ lệ |
| --- | --- | --- | --- | --- | --- |
| **Trước cải tiến assertion (`01-first`)** | `6 passed` | `40` | `15` | `69, 81-103, 114, 123-125` | **`62%`** |
| **Sau cải tiến assertion (`02-review`)** | `6 passed` | `40` | `15` | `69, 81-103, 114, 123-125` | **`62%`** |
| **Sau mở rộng Strategy + hồ sơ kênh (Mục 14–16)** | `6 passed` | `47` | `18` | `86, 98-120, 131, 140-142, 152-156` | **`62%`** |

- **Giải thích khoảng trống (`62% < 90%`):** Toàn bộ `AssignJobService` đạt **100% câu lệnh**; các dòng thiếu thuộc `JobManagementService` cùng tệp. Theo Mục 8 & 9, Agent **không viết thay 8 ca biên (`SV-01..SV-08`)** mà liệt kê riêng tại [`02-review.md`](02-review.md) §2.2 và [`PHIEU_REVIEW.md`](PHIEU_REVIEW.md) §2 để sinh viên tự hoàn thiện.

---

## 5. Đối chiếu dữ liệu bền vững trên phiên bản gốc (QA tích hợp `[Mô phỏng]`)

- **Bằng chứng:** [`03-persistence/persistence-check.md`](03-persistence/persistence-check.md), tệp test chính `tests/test_persistence_integration.py`.
- **Thiết kế kiểm chứng:** Dùng tệp SQLite tạm thật (`tmp_path`), tạo phiếu mới `A101-INT` và kỹ thuật viên sẵn sàng qua `JobRepository` thật, gọi `POST /jobs/{job_id}/assign`, rồi mở **kết nối `sqlite3.connect()` thô hoàn toàn mới** (không qua ORM cache) để đối chiếu trực tiếp `status`, `assignee_id`, `assignee_email`, đồng thời tách riêng bằng chứng **"đã lên lịch"** khỏi **"đã ghi vào bảng `notifications` & đọc qua `GET /notifications`"**.
- **Kết quả trên phiên bản gốc:** `1 passed in 1.37s` → **Phiên bản gốc đã lưu đúng** (`status='assigned'`, đúng `assignee_id`, đúng 1 lần lên lịch và 1 bản ghi trong hộp thư).

---

## 6. Lỗi mô phỏng, Bản sửa tối thiểu & Vì sao Mock bỏ lọt lỗi SQL (Kỹ sư bảo trì `[Mô phỏng]`)

- **Bằng chứng:** [`04-fix/fix-report.md`](04-fix/fix-report.md), [`04-fix/simulated-bug.diff`](04-fix/simulated-bug.diff).
- **Nhãn phân loại:** **`Lỗi mô phỏng`** (thực hiện độc lập tại `scratch/a101-sim-bug`, sau đó đã dọn dẹp; repo gốc hoàn toàn không bị pha tạp thay đổi mô phỏng).
- **Bằng chứng trước–sau trên bản sao tạm:**
  - **Trước sửa (bỏ `status = :new_status` trong `UPDATE repair_jobs`):**
    - `tests/test_job_service.py` (dùng `MagicMock(spec=JobRepository)`): **`6/6 PASSED`** (bỏ lọt lỗi!).
    - `tests/test_persistence_integration.py` (đọc SQLite qua kết nối `sqlite3` mới): **`1/1 FAILED`** (`API trả status='assigned' nhưng SQLite vẫn giữ status='unassigned'`).
  - **Sau sửa tối thiểu (khôi phục `SET status = :new_status,`):** **`30/30 PASSED`** trong `16.04s`.
- **Vì sao Unit Test dùng Mock bỏ lọt lỗi SQL:** Mock thay thế hoàn toàn `SQLAlchemyJobRepository`, trả trực tiếp `RepairJob(status=JobStatus.ASSIGNED)` trong bộ nhớ mà không chạy câu SQL `UPDATE`; đồng thời phản hồi API dựng từ đối tượng bộ nhớ nên che giấu sai lệch trên đĩa cho tới khi đọc lại bằng một kết nối DB mới.

---

## 7. Phân tích tác động & Thiết kế mới — Mở rộng kênh nhận tin (Kỹ thuật viên, Kiến trúc sư & Lập trình viên `[Mô phỏng]`)

- **Bằng chứng thiết kế:** [`05-impact.md`](05-impact.md), sơ đồ trước ([`diagrams-before/`](diagrams-before/)) và sơ đồ sau ([`diagrams-after/`](diagrams-after/)).
- **Kiến trúc Strategy + Factory tuân thủ OCP & DIP:**
  - `src/notification/strategy.py`: `NotificationStrategy.send(recipient, message)`, `InAppNotificationStrategy` (tái sử dụng `InAppNotificationDispatcher`), `EmailNotificationStrategy` (ghi hộp thư giả lập cục bộ `email_outbox` trong SQLite, không dùng SMTP thật).
  - `src/notification/factory.py`: `get_notification_strategy(preference, ...)` và `PreferenceNotificationStrategy` đặt **ngoài `AssignJobService`**, chọn kênh theo `recipient.notification_preference` (`None` mặc định `IN_APP`).
  - `src/service/job_service.py`: Giữ nguyên chữ ký công khai `AssignJobService.assign(actor, job_id, assignee_email, schedule_task)`, phụ thuộc duy nhất `NotificationStrategy`, **0 nhánh chọn kênh trong `assign`**.
  - **Kiểm chứng OCP kênh thứ ba (`SMS`):** `test_ocp_adding_third_channel_requires_zero_changes_to_assign_job_service` chứng minh thêm chiến lược mới và đăng ký tại Factory không cần sửa bất kỳ dòng nào trong `AssignJobService`.
  - **Migration bảo toàn dữ liệu cũ:** `init_db()` trong `src/db/database.py` kiểm tra `inspect(engine).get_columns("users")` và tự chạy `ALTER TABLE users ADD COLUMN notification_preference VARCHAR(32) NOT NULL DEFAULT 'IN_APP'` nếu nâng cấp từ DB Tutorial 6.
  - **API & UI hồ sơ:** `GET /auth/me` trả `notification_preference`; `PUT /users/{user_id}/notification-preference` & `PATCH /auth/me/notification-preference` kiểm tra quyền phía máy chủ (chỉ chính KTV đó được đổi); `GET /notifications/emails` trả email cục bộ của đúng người dùng; cập nhật thẻ chọn kênh & hộp thư email trong `src/static/index.html` và `src/static/app.js`.

### Danh sách tệp thay đổi / bổ sung trong repo
- **Mã nguồn thêm mới:** `src/notification/strategy.py`, `src/notification/factory.py`.
- **Mã nguồn cập nhật:** `src/domain/repair_job.py`, `src/db/models.py`, `src/db/database.py`, `src/db/seed.py`, `src/repository/job_repository.py`, `src/repository/notification_repository.py`, `src/notification/dispatcher.py`, `src/service/job_service.py`, `src/api/schemas.py`, `src/api/dependencies.py`, `src/api/auth_router.py`, `src/api/job_router.py`, `src/api/notification_router.py`, `src/main.py`, `src/static/index.html`, `src/static/app.js`.
- **Kiểm thử thêm/cập nhật:** `tests/test_job_service.py`, `tests/test_job_router.py`, `tests/test_persistence_integration.py`, `tests/test_notification_channels.py`, `tests/test_unit_service.py`.
- **Tài liệu & Sơ đồ cập nhật:** `README.md`, `spec_assign_job.md`, `docs/02-requirements.md`, `docs/04-backlog.md`, `docs/05-design.md`, `docs/07-traceability.md`, `docs/diagrams/classes.mmd`, `docs/diagrams/assign.mmd`, `docs/diagrams/use-case.mmd`, và toàn bộ thư mục `docs/tutorial7/runs/20261218-1540/`.

---

## 8. Kết quả hồi quy toàn bộ & Giới hạn còn lại (QA hồi quy `[Mô phỏng]`)

- **Bằng chứng:** [`06-regression/regression-report.md`](06-regression/regression-report.md).
- **Lệnh chạy cuối & Kết quả thật:**
  - `.\.venv\Scripts\python.exe -m pytest tests -v` → **`41 passed, 0 failed, 0 skipped`** (`46.92s`, 1 cảnh báo `StarletteDeprecationWarning`).
  - `.\.venv\Scripts\python.exe -m pytest tests -v --cov=src --cov-report=term-missing` → Độ phủ tổng **`94%`** (`940` Stmts, `58` Miss; riêng `strategy.py`, `factory.py`, `dispatcher.py`, `database.py`, `models.py`, `main.py`, `job_router.py`, `notification_router.py` đều đạt **`100%`**). *(Ghi nhận trung thực: khi bật line-tracing `--cov=src` đồng thời 5 luồng trên 100 bản ghi, `NFR-01` tăng latency vượt ngưỡng 500ms lên `591.77ms`; khi chạy không có overhead coverage, `NFR-01` và toàn bộ `41/41` ca đều đạt.)*
  - `.\.venv\Scripts\ruff.exe check src tests scripts` → **`All checks passed!`** (0 lỗi).
- **Các kịch bản Mục 16 đã xác minh thành công:**
  - Chưa chọn / Nâng cấp từ DB Tutorial 6 / Chọn `IN_APP` → 1 tin nội bộ, 0 email.
  - Chọn `EMAIL`, tải lại hồ sơ (`GET /auth/me`), giao phiếu → 1 email cục bộ đúng địa chỉ & nội dung, 0 tin nội bộ.
  - Ca thất bại (`409` Bình bận) → 0 tin nội bộ & 0 email.
  - **10 cặp yêu cầu đồng thời thật** (`threading.Barrier(2)`) giữa An (`IN_APP`) và Chi (`EMAIL`) → 10/10 cặp đạt `{200, 409}`, đúng 1 bản ghi phân công và đúng 1 thông báo ở kênh của người thắng.
  - Hai người nhận liên tiếp (Chi `EMAIL`, An `IN_APP`) → đúng kênh, đúng người nhận, cô lập phiếu & hộp thư.
  - Đổi kênh người khác (`403 FORBIDDEN`) và nhập kênh sai (`400 INVALID_REQUEST`, không `422`) → bị từ chối và giữ nguyên lựa chọn cũ.
- **Giới hạn & Hạng mục chưa xác minh:**
  1. Thẻ chọn kênh & hộp thư email mới trên UI (`index.html`/`app.js`) mới kiểm thử qua API + SQLite thật (`TestClient`), **chưa mở trình duyệt trực tiếp để chụp ảnh màn hình UI mới**.
  2. Tác vụ nền vẫn dùng `FastAPI BackgroundTasks` trong tiến trình (chưa có outbox worker phục hồi khi tiến trình sập ngay sau commit).
  3. Chưa chạy `mmdc` (máy không cài sẵn `mermaid-cli`); các sơ đồ Mermaid đã rà soát cú pháp thủ công.
