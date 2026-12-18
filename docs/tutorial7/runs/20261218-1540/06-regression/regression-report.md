# 06 — Kết Quả Hồi Quy Toàn Hệ Thống & Kênh Thông Báo (`regression-report.md`)

> **Vai thực hiện:** Lập trình viên và QA hồi quy `[Mô phỏng]`.  
> **Cơ sở dữ liệu thử:** SQLite tạm cô lập theo từng test (`tmp_path`), hoàn toàn tách biệt khỏi `a101_demo.db`, không cấu hình SMTP thật.

---

## 1. Tổng hợp lệnh chạy & Kết quả thật

| Lệnh chạy | Kết quả | Thời gian | Ghi chú phạm vi |
| --- | --- | --- | --- |
| `.\.venv\Scripts\python.exe -m pytest tests -v` | **`41 passed, 0 failed, 0 skipped`** | `46.92s` | Toàn bộ 7 tệp test (18 cũ + 23 mới). `1` cảnh báo phụ thuộc `StarletteDeprecationWarning`. |
| `.\.venv\Scripts\python.exe -m pytest tests -v --cov=src --cov-report=term-missing` | **`40 passed, 1 failed` (`NFR-01` quá ngưỡng 500ms do overhead đo phủ `sys.settrace`: `p95=591.77ms`), độ phủ tổng `94%`** | `51.98s` | Ghi nhận trung thực: khi bật `pytest-cov` line-tracing đồng thời 5 luồng trên 100 bản ghi, `NFR-01` tăng latency do công cụ đo; khi chạy không có overhead coverage (`pytest tests -v`), cả **`41/41` đạt**. |
| `.\.venv\Scripts\ruff.exe check src tests scripts` | **`All checks passed!`** (0 lỗi) | `< 1s` | Kiểm tra toàn bộ mã nguồn, bộ test cũ và mới, kịch bản benchmark. |

---

## 2. Đối chiếu từng tình huống bắt buộc (Mục 16)

| Tình huống Mục 16 | Ca kiểm thử xác minh | Điều đã chứng minh bằng kết quả thật | Trạng thái |
| --- | --- | --- | --- |
| **Fixture Unit Test tiêm `MagicMock(spec=NotificationStrategy)`** | `tests/test_job_service.py` (6 ca), `tests/test_unit_service.py` (3 ca) | Giữ nguyên ý nghĩa toàn bộ test cũ; `AssignJobService` chỉ gọi `notification_strategy.send(recipient, message)` sau commit, không có nhánh chọn kênh. | **Đạt** |
| **Chưa chọn / Nâng cấp DB cũ / Chọn `IN_APP`** | `test_legacy_database_migration_preserves_users_and_defaults_to_in_app`, `test_default_or_in_app_channel_creates_only_in_app_notification` | DB schema Tutorial 6 (chưa có cột `notification_preference`) nâng cấp tự động qua `init_db()`, bảo toàn bản ghi cũ, mặc định `IN_APP`; giao phiếu tạo đúng **1 tin nội bộ** và **0 email**. | **Đạt** |
| **Chọn `EMAIL`, lưu, tải lại và giao phiếu** | `test_email_channel_persists_across_reload_and_sends_only_local_email` | `PUT /users/{id}/notification-preference` lưu `EMAIL`; tải lại qua `GET /auth/me` vẫn là `EMAIL`; giao phiếu sinh đúng **1 thư thử cục bộ** (`GET /notifications/emails`) đúng địa chỉ & nội dung phòng `CH-EMAIL`, **0 tin nội bộ**. | **Đạt** |
| **Lỗi, giao trùng và 10 cặp đồng thời thật** | `test_failed_assign_creates_zero_notifications_and_10_concurrent_pairs_mixed_channels`, `test_nfr02_concurrent_assign_integrity_10_trials` | Ca thất bại (`409` Bình bận) tạo **0 tin nội bộ & 0 email**. **10 cặp đồng thời thật** (`threading.Barrier(2)`) tranh chấp giữa An (`IN_APP`) và Chi (`EMAIL`): 10/10 cặp trả `{200, 409 JOB_ALREADY_ASSIGNED}`, ghi đúng 1 lần vào SQLite và sinh đúng **1 thông báo tổng cộng** ở đúng kênh của người thắng. | **Đạt** |
| **Hai người nhận liên tiếp khác kênh (Chi `EMAIL`, An `IN_APP`)** | `test_two_consecutive_recipients_chi_email_and_an_in_app_isolated` | Giao 2 phiếu khác nhau liên tiếp: Chi nhận đúng 1 email (0 tin nội bộ mới) và chỉ thấy phiếu của Chi; An nhận đúng 1 tin nội bộ (0 email) và chỉ thấy phiếu của An. | **Đạt** |
| **Đổi kênh của người khác & nhập kênh sai** | `test_reject_changing_other_users_channel_and_invalid_channel_keeps_old_value` | An đổi kênh của Chi → `403 FORBIDDEN`; Điều phối viên đổi kênh của Chi → `403 FORBIDDEN`; nhập `"SMS"`, `""`, `123`, `{}` → `400 INVALID_REQUEST` (không `422`); lựa chọn cũ (`EMAIL` của Chi, `IN_APP` của An) giữ nguyên. | **Đạt** |
| **Chứng minh OCP khi thêm kênh thứ ba (`SMS`)** | `test_ocp_adding_third_channel_requires_zero_changes_to_assign_job_service` | Thêm `SmsNotificationStrategy` và đăng ký tại Factory — chạy qua `AssignJobService.assign` mà **không sửa 1 dòng nào trong `AssignJobService`**. | **Đạt** |

---

## 3. Phân biệt thử xung đột bằng Mock vs. thử 2 yêu cầu đồng thời thật

| Tiêu chí | Thử xung đột bằng Mock (`tests/test_job_service.py`) | Thử 2 yêu cầu đồng thời thật (`test_notification_channels.py` & `test_nfr_verification.py`) |
| --- | --- | --- |
| **Cơ chế** | Gán `mock_job_repo.assign_job_atomic.side_effect = JobAlreadyAssignedError(...)` trên 1 luồng duy nhất. | Chạy 2 luồng thật (`ThreadPoolExecutor(max_workers=2)`) đồng bộ xuất phát bằng `threading.Barrier(2)` gọi đồng thời `POST /jobs/{job_id}/assign` vào cùng 1 tệp SQLite (WAL + `BEGIN IMMEDIATE`). |
| **Điều chứng minh được** | Khi Repository ném `JobAlreadyAssignedError`, `AssignJobService` lan truyền đúng lỗi và **không** lên lịch thông báo. | Khóa ghi SQLite `BEGIN IMMEDIATE` + câu `UPDATE ... WHERE status='unassigned' AND assignee_id IS NULL` thực sự chống được race condition ở mức cơ sở dữ liệu (10/10 cặp: đúng 1 `200`, đúng 1 `409`, đúng 1 bản ghi thông báo ở kênh của người thắng). |
| **Điều KHÔNG chứng minh được** | Không phát hiện được lỗi thiếu khóa giao dịch hay sai mệnh đề `WHERE` trong SQL. | Chậm hơn unit test mock và phụ thuộc máy chủ/DB thử độc lập. |

---

## 4. Phạm vi đo phủ mã nguồn & Phần chưa xác minh

### 4.1. Độ bao phủ toàn dự án (`src/` — 94%)
- **Tổng:** `940` câu lệnh, `58` chưa chạy, đạt **`94%`**.
- **Các mô-đun cốt lõi & mới của Tutorial 7:**
  - `src/notification/strategy.py`: `22` Stmts, `0` Miss → **`100%`**
  - `src/notification/factory.py`: `31` Stmts, `0` Miss → **`100%`**
  - `src/notification/dispatcher.py`: `21` Stmts, `0` Miss → **`100%`**
  - `src/api/notification_router.py`: `13` Stmts, `0` Miss → **`100%`**
  - `src/api/job_router.py`: `26` Stmts, `0` Miss → **`100%`**
  - `src/db/database.py`: `41` Stmts, `0` Miss → **`100%`**
  - `src/db/models.py`: `51` Stmts, `0` Miss → **`100%`**
  - `src/main.py`: `73` Stmts, `0` Miss → **`100%`**
  - `src/service/job_service.py`: `47` Stmts, `1` Miss (dòng `105` — đã chừa cho sinh viên ở `SV-03`) → **`98%`**
  - `src/api/auth_router.py`: `31` Stmts, `2` Miss (dòng `76-81` của alias `PATCH /auth/me/notification-preference`) → **`94%`**

### 4.2. Phần giao diện & Hạng mục chưa xác minh (Ghi rõ trung thực)
- **Giao diện chọn kênh mới (`src/static/index.html`, `src/static/app.js`):** Đã hoàn thiện thẻ **"Kênh nhận thông báo của tôi"** (`#preference-card`, gọi `PUT /users/{id}/notification-preference`) và thẻ **"Hộp thư Email cục bộ (giả lập)"** (`#email-inbox-card`, gọi `GET /notifications/emails`) với đầy đủ luồng nạp lại từ `GET /auth/me`. Tuy nhiên trong phiên chạy Tutorial 7 này, toàn bộ hành vi chọn kênh, lưu bền vững và phân phối email/in-app được **kiểm chứng tự động qua API + SQLite thật (`TestClient`)**, **chưa mở trình duyệt trực tiếp để chụp ảnh màn hình UI chọn kênh mới** (luồng UI cơ bản 7/7 bước đã được xác minh trên trình duyệt ở Tutorial 6 trong `docs/06-review.md`).
- **Môi trường không dùng khóa bí mật trong log:** Toàn bộ log sử dụng token/secret giả phục vụ test (`TEST_JWT_SECRET`), không chứa thông tin từ `.env` thật.

---

## 5. Log rút gọn lần chạy hồi quy cuối (`41 passed`)

```text
Command: .\.venv\Scripts\python.exe -m pytest tests -v
============================= test session starts =============================
platform win32 -- Python 3.12.13, pytest-8.4.2, pluggy-1.7.0
rootdir: D:\Tuto6_7\a101-helpdesk
configfile: pyproject.toml
plugins: anyio-4.16.0, platformdirs-4.15.1, cov-6.3.0
collected 41 items

tests\test_assign_job_contract.py ............                           [ 29%]
tests\test_job_router.py ........                                        [ 48%]
tests\test_job_service.py ......                                         [ 63%]
tests\test_nfr_verification.py ...                                       [ 70%]
tests\test_notification_channels.py ........                             [ 90%]
tests\test_persistence_integration.py .                                  [ 92%]
tests\test_unit_service.py ...                                           [ 100%]

======================= 41 passed, 1 warning in 46.92s ========================
```
