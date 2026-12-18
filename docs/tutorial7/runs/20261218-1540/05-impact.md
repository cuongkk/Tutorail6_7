# 05 — Phân Tích Tác Động & Thiết Kế Mở Rộng Kênh Nhận Thông Báo (`05-impact.md`)

> **Vai thực hiện:** Kỹ thuật viên và Kiến trúc sư (nhận định mô phỏng đánh dấu `[Mô phỏng]`).  
> **Thời điểm lập:** Trước khi thay đổi bất kỳ mã nguồn ứng dụng nào cho tính năng chọn kênh nhận thông báo.

---

## 1. Yêu cầu thay đổi từ Kỹ thuật viên `[Mô phỏng]`

- **Nhu cầu:** Khi di chuyển giữa các phòng học, một số kỹ thuật viên muốn nhận thông báo phân công qua **Email** (hộp thư giả lập cục bộ trong phạm vi demo A101, không dùng SMTP thật), trong khi người khác vẫn muốn giữ thông báo **trong ứng dụng (`IN_APP`)**.
- **Quy tắc nghiệp vụ:**
  1. Hai kênh hợp lệ hiện tại: `IN_APP` (kênh sẵn có của A101, tương ứng vai trò kênh mặc định thay cho `PUSH` trong ví dụ của sách) và `EMAIL` (ghi vào hộp thư email cục bộ giả lập trong SQLite).
  2. Tài khoản cũ chưa từng chọn kênh (`NULL` hoặc bản ghi tạo từ Tutorial 6) tự động kế thừa kênh mặc định `IN_APP` — **không phá vỡ hành vi cũ**.
  3. Kỹ thuật viên chỉ được xem và thay đổi kênh nhận tin của **chính mình**; mọi nỗ lực đổi kênh của người khác (`403 FORBIDDEN`) hoặc gửi kênh không hợp lệ (`400 INVALID_REQUEST`, không trả `422`) phải bị từ chối và giữ nguyên lựa chọn cũ.
  4. Lựa chọn kênh lưu bền vững trong SQLite và còn nguyên sau khi tải lại trang.
  5. Mỗi lần giao phiếu hợp lệ chỉ phát sinh **đúng 1 thông báo** qua đúng kênh của người nhận (chọn `IN_APP` → 1 tin nội bộ, 0 email; chọn `EMAIL` → 1 email cục bộ, 0 tin nội bộ). Hai yêu cầu liên tiếp cho hai kỹ thuật viên có cấu hình khác nhau (ví dụ Chi chọn `EMAIL`, An chọn `IN_APP`) phải đi đúng kênh của từng người.

---

## 2. Bảng Phân Tích Tác Động Toàn Hệ Thống

| Thành phần | Hành vi cũ (Tutorial 6) | Thay đổi đề xuất (Tutorial 7) | Rủi ro | Cách xử lý dữ liệu cũ / Giảm thiểu rủi ro | Kiểm thử cần có |
| --- | --- | --- | --- | --- | --- |
| **DB Schema & Migration** (`src/db/models.py`, `src/db/database.py`, `src/db/seed.py`) | Bảng `users` chỉ có `id, email, full_name, password_hash, role, availability, created_at`. Chỉ có bảng `notifications` cho tin nội bộ. | 1) Thêm cột `notification_preference` (`VARCHAR(32)`, mặc định `'IN_APP'`) trên `UserModel`.<br>2) Thêm cơ chế migration idempotent trong `init_db()`: kiểm tra `PRAGMA table_info(users)` và chạy `ALTER TABLE users ADD COLUMN notification_preference VARCHAR(32) NOT NULL DEFAULT 'IN_APP'` nếu cột chưa tồn tại.<br>3) Thêm bảng `email_outbox` (`id`, `job_id`, `recipient_id`, `recipient_email`, `subject`, `body`, `event_key` UNIQUE, `created_at`) cho hộp thư email cục bộ giả lập. | Lỗi `OperationalError: no such column` khi mở file DB SQLite đã tạo từ Tutorial 6 (như `a101_demo.db`) nếu chỉ dựa vào `create_all()`. | `init_db()` tự phát hiện thiếu cột qua `PRAGMA table_info(users)` và `ALTER TABLE` an toàn, giữ nguyên 100% bản ghi cũ. Nếu dòng cũ có `NULL`, tầng đọc chuẩn hóa về `IN_APP`. | Test nâng cấp từ schema DB cũ (không có cột `notification_preference`) chạy `init_db()` → bản ghi cũ nguyên vẹn, mặc định `IN_APP`. |
| **Domain** (`src/domain/repair_job.py`) | Có `User`, `Technician`, `RepairJob`, `Notification`. Chưa có enum kênh thông báo và thực thể email cục bộ. | Thêm `NotificationChannel(StrEnum)` (`IN_APP`, `EMAIL`), trường `notification_preference: NotificationChannel = NotificationChannel.IN_APP` trên `User`/`Technician`, trường tùy chọn `assignee_notification_preference: NotificationChannel = NotificationChannel.IN_APP` trên `RepairJob`, và dataclass `EmailMessage` + `NotificationRecipient`. | Phá vỡ chữ ký khởi tạo `User(...)` / `RepairJob(...)` trong test cũ. | Đặt giá trị mặc định `NotificationChannel.IN_APP` cho mọi trường mới để 100% tương thích ngược với test cũ. | Chạy lại toàn bộ 18 test cũ + test mới. |
| **Notification Strategy & Factory** (`src/notification/strategy.py`, `src/notification/factory.py`, `src/notification/dispatcher.py`) | Chỉ có `NotificationDispatcher` và `InAppNotificationDispatcher`. | 1) `src/notification/strategy.py`: tạo `NotificationStrategy(ABC)` với `send(recipient, message)`, `InAppNotificationStrategy` (tái sử dụng `InAppNotificationDispatcher` / `NotificationRepository`), và `EmailNotificationStrategy` (ghi `EmailOutboxRepository`).<br>2) `src/notification/factory.py`: tạo `get_notification_strategy(preference, ...)` dùng bảng đăng ký mở rộng (`_STRATEGY_REGISTRY` + `register_notification_strategy`) và `PreferenceNotificationStrategy(NotificationStrategy)` đặt **bên ngoài Service**. | Lỗi ghi trùng thông báo khi tác vụ nền chạy lặp hoặc dùng sai kênh giữa 2 request liên tiếp nếu cache strategy dùng chung sai cách. | Giữ khóa `UNIQUE(event_key)` ở cả `notifications` và `email_outbox`; `PreferenceNotificationStrategy` gọi `get_notification_strategy(recipient.notification_preference)` theo từng sự kiện phân công (không lưu trạng thái mutable theo phiên). | Unit test cho `get_notification_strategy` (`None` → `IN_APP`, `IN_APP`, `EMAIL`, kênh sai → lỗi), test mở rộng thêm kênh thứ 3 giả lập không sửa Service. |
| **Service** (`src/service/job_service.py`) | `AssignJobService` phụ thuộc `NotificationDispatcher`, gọi `schedule_task(dispatcher.dispatch_assignment, ...)`. | `AssignJobService` phụ thuộc giao diện `NotificationStrategy`; **giữ nguyên chữ ký công khai `assign(*, actor, job_id, assignee_email, schedule_task)`**; tạo `NotificationRecipient` + `message` và gọi `schedule_task(self._notification_strategy.send, recipient, message)` sau khi DB commit. **Không có bất kỳ nhánh `if/elif` chọn kênh nào trong `assign`.** Bổ sung `update_notification_preference` trên `JobManagementService` (hoặc service hồ sơ). | Làm hỏng fixture unit test cũ đang tiêm `NotificationDispatcher`. | Cập nhật fixture unit test tiêm `MagicMock(spec=NotificationStrategy)` theo Mục 16; giữ `InAppNotificationDispatcher` trong `app.state.notification_dispatcher` để không hỏng test idempotency cũ. | Unit test `test_job_service.py` với `MagicMock(spec=NotificationStrategy)`, kiểm tra không có logic chọn kênh trong `assign`. |
| **Repository** (`src/repository/job_repository.py`, `src/repository/notification_repository.py`) | `assign_job_atomic` chỉ đọc `id, email, role, availability` của KTV. | `assign_job_atomic` đọc thêm cột `notification_preference` trong cùng giao dịch `BEGIN IMMEDIATE` (tránh truy vấn thừa và đảm bảo nhất quán tại thời điểm ghi). Thêm `update_notification_preference(user_id, preference)` trên `JobRepository` và `EmailOutboxRepository` (`SQLAlchemyEmailOutboxRepository`). | Sai lệch nếu đọc `notification_preference` ngoài giao dịch ghi. | Đọc ngay trong cùng `SELECT` trong giao dịch `BEGIN IMMEDIATE`; chuẩn hóa `NULL` về `IN_APP`. | Integration test lưu preference, tải lại, và 10 cặp tranh chấp đồng thời. |
| **API & Giao diện** (`src/api/auth_router.py`, `src/api/notification_router.py`, `src/api/schemas.py`, `src/static/*`) | `GET /auth/me` trả `{id, email, full_name, role}`; chỉ có `GET /notifications`. UI chưa có mục đổi kênh và xem hộp thư email cục bộ. | 1) `GET /auth/me` trả thêm `notification_preference`.<br>2) Thêm `PUT /users/{user_id}/notification-preference` (kiểm tra phía máy chủ: chỉ chính kỹ thuật viên đó mới được đổi; đổi của người khác → `403 FORBIDDEN`; kênh sai → `400 INVALID_REQUEST`).<br>3) Thêm `GET /notifications/emails` trả email cục bộ của đúng `current_user`.<br>4) Giao diện: thẻ "Cài đặt kênh nhận thông báo" cho kỹ thuật viên + hiển thị "Hộp thư Email cục bộ (giả lập)". | Kỹ thuật viên đổi kênh của người khác qua API trực tiếp hoặc gửi kênh không tồn tại (`SMS`) trả `422` thay vì `400`. | Kiểm tra quyền `actor.role == TECHNICIAN and actor.id == target_user_id` ở phía máy chủ; `RequestValidationError` tự chuyển sang `400 INVALID_REQUEST`. | Test API: đổi kênh của mình (`200`), tải lại vẫn còn, đổi của người khác (`403`), nhập kênh sai (`400`), test 2 người nhận liên tiếp (Chi `EMAIL`, An `IN_APP`). |

---

## 3. Phân tích hệ quả nếu thêm nhánh chọn kênh trực tiếp vào `AssignJobService.assign`

Giả sử triển khai theo cách ngắn hạn là đặt khối điều kiện ngay trong `AssignJobService.assign`:
```python
# PHẢN MẪU (KHÔNG ÁP DỤNG)
if tech.notification_preference == "EMAIL":
    schedule_task(email_sender.send_email, ...)
elif tech.notification_preference == "IN_APP":
    schedule_task(in_app_dispatcher.dispatch_assignment, ...)
```
Hệ quả kỹ thuật nghiêm trọng:
1. **Vi phạm Nguyên tắc Đóng/Mở (OCP):** Mỗi lần nghiệp vụ thêm kênh mới (`SMS`, `Zalo`, `Slack`, `Push`), lập trình viên bắt buộc phải **mở lại và sửa mã nguồn cốt lõi của `AssignJobService.assign`** — hàm vốn đang gánh trách nhiệm phân công nhạy cảm nhất hệ thống. Nguy cơ gây lỗi hồi quy lên luồng phân công và kiểm soát quyền tăng theo số kênh.
2. **Vi phạm Nguyên tắc Đảo ngược Phụ thuộc (DIP):** `AssignJobService` (tầng nghiệp vụ cấp cao) bị cột chặt vào các lớp gửi tin cụ thể (`EmailSender`, `InAppDispatcher`, sau này là `SmsClient`) ở tầng hạ tầng cấp thấp. Khi đổi thư viện gửi email hoặc định dạng payload, phải sửa cả tầng Service.
3. **Phình to số lượng phụ thuộc & làm nặng Unit Test:** Hàm khởi tạo `AssignJobService.__init__` phải nhận thêm tham số cho từng kênh (`in_app_sender`, `email_sender`, `sms_sender`...), khiến mọi fixture unit test phải tạo và cấu hình hàng loạt mock cho các kênh không liên quan đến logic phân công.
4. **Trộn lẫn hai lý do thay đổi (vi phạm SRP):** Quy tắc *khi nào phân công hợp lệ* bị trộn với quy tắc *định tuyến tin nhắn tới kênh nào*.

---

## 4. Vai trò của OCP & DIP trong Thiết kế Strategy + Factory được chọn

- **Đảo ngược phụ thuộc (DIP):** `AssignJobService` chỉ biết duy nhất giao diện trừu tượng `NotificationStrategy` với phương thức `send(recipient, message)`. Tầng nghiệp vụ không nhập (import) bất kỳ lớp cài đặt kênh cụ thể nào (`InAppNotificationStrategy`, `EmailNotificationStrategy`).
- **Đóng/Mở (OCP):**
  - `AssignJobService` **đóng với việc sửa đổi** khi thêm kênh mới.
  - Hệ thống thông báo **mở cho việc mở rộng** qua hai điểm cắm độc lập ngoài Service:
    1. Tạo lớp chiến lược mới kế thừa `NotificationStrategy` trong `src/notification/strategy.py` (ví dụ `SmsNotificationStrategy`).
    2. Đăng ký chiến lược đó vào bảng ánh xạ của `get_notification_strategy(preference)` trong `src/notification/factory.py`.
- **Xử lý hai người nhận khác kênh liên tiếp:** `create_app()` tiêm `PreferenceNotificationStrategy` (thuộc `src/notification/factory.py`, bên ngoài `AssignJobService`) làm cài đặt `NotificationStrategy`. Khi tác vụ nền chạy sau commit, `PreferenceNotificationStrategy.send(recipient, message)` gọi `get_notification_strategy(recipient.notification_preference, ...)` để chọn đúng chiến lược cho từng kỹ thuật viên — đảm bảo mỗi yêu cầu dùng đúng kênh của người nhận đó mà `AssignJobService` không hề có một câu lệnh `if` chọn kênh nào.
