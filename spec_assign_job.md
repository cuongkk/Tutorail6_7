# Đặc tả Hợp đồng API — Phân công phiếu sự cố (`spec_assign_job.md`)

> **Căn cứ triển khai cho phiên bản A101.** Tên trường, mã HTTP và mã lỗi trong tài liệu này được dùng thống nhất giữa tài liệu, mã nguồn backend, giao diện web và bộ kiểm thử.  
> **Liên kết Gherkin:** [`features/assign_job.feature`](features/assign_job.feature)  
> **Liên kết Yêu cầu & Thiết kế:** `FR-01`, `FR-04`, `FR-05`, `FR-06`, `NFR-02`, `NFR-03`, `docs/05-design.md`, `docs/diagrams/assign.mmd`.

---

## 1. Thông tin chung & Tác nhân

- **Endpoint:** `POST /jobs/{job_id}/assign`
- **Tham số đường dẫn:** `job_id` — chuỗi UUID hợp lệ (ví dụ phiếu A101: `11111111-1111-4111-8111-111111111111`).
- **Xác thực bắt buộc:** Header `Authorization: Bearer <JWT>`.
- **Tác nhân được phép:** Người dùng đã xác thực mang vai trò `coordinator` (điều phối viên).
- **Tác nhân bị từ chối:** Người dùng mang vai trò `technician` (kỹ thuật viên), kể cả khi gọi trực tiếp API ngoài giao diện để tự phân công (`403 Forbidden`).

---

## 2. Dữ liệu yêu cầu (Request Body)

- **Content-Type:** `application/json`
- **Ví dụ hợp lệ:**

```json
{
  "assignee_email": "an@example.test"
}
```

- **Quy tắc kiểm tra đầu vào:**
  - `assignee_email` là trường bắt buộc, kiểu chuỗi, được chuẩn hóa bỏ khoảng trắng hai đầu và chuyển chữ thường.
  - Định dạng email phải hợp lệ theo cú pháp `local@domain.tld` và **hỗ trợ miền thử nghiệm** như `.test` (ví dụ `an@example.test`).
  - Mọi trường hợp thiếu trường, sai kiểu, JSON không hợp lệ, email sai định dạng, hoặc `job_id` không phải UUID hợp lệ phải trả **HTTP `400`** (xử lý lỗi kiểm tra dữ liệu của FastAPI để **không trả `422`** trái hợp đồng).

---

## 3. Điều kiện tiên quyết & Giao dịch nguyên tử

Trong cùng một giao dịch SQLite (`BEGIN IMMEDIATE`, bật WAL mode và `busy_timeout`):

1. Xác minh phiếu có `job_id` tồn tại; nếu không có → rollback, trả `404 JOB_NOT_FOUND`.
2. Kiểm tra phiếu phải đang ở trạng thái `unassigned` và `assignee_id IS NULL`; nếu đã giao → rollback, trả `409 JOB_ALREADY_ASSIGNED`.
3. Kiểm tra `assignee_email` thuộc một tài khoản có `role = 'technician'`; nếu không tồn tại hoặc thuộc vai trò khác → rollback, trả `409 ASSIGNEE_NOT_TECHNICIAN`.
4. Kiểm tra kỹ thuật viên có `availability = 'AVAILABLE'` tại thời điểm ghi; nếu là `BUSY` → rollback, trả `409 TECH_UNAVAILABLE`.
5. Thực thi câu lệnh cập nhật có điều kiện:
   ```sql
   UPDATE repair_jobs
   SET status = 'assigned',
       assignee_id = :tech_id,
       assignee_email = :tech_email,
       updated_at = :now
   WHERE id = :job_id
     AND status = 'unassigned'
     AND assignee_id IS NULL
   ```
   Nếu `rowcount == 0` (tranh chấp đồng thời) → rollback, trả `409 JOB_ALREADY_ASSIGNED`.
6. Thực hiện `COMMIT` chốt đồng thời `status = 'assigned'`, `assignee_id` và `assignee_email`.

---

## 4. Phản hồi thành công (HTTP 200)

```json
{
  "job_id": "11111111-1111-4111-8111-111111111111",
  "assignee_email": "an@example.test",
  "status": "assigned"
}
```

---

## 5. Bảng mã trạng thái & Hợp đồng lỗi

Mọi phản hồi lỗi đều dùng cấu trúc JSON thống nhất:

```json
{
  "code": "TECH_UNAVAILABLE",
  "message": "Kỹ thuật viên đang bận"
}
```

| HTTP | Mã lỗi (`code`) | Điều kiện kích hoạt | Thông điệp chuẩn (`message`) | Tác động dữ liệu & thông báo |
| --- | --- | --- | --- | --- |
| **200** | *(không phải lỗi)* | Điều phối viên hợp lệ, phiếu `unassigned`, kỹ thuật viên `AVAILABLE`. | Trả `{job_id, assignee_email, status}`. | Lưu `status = assigned` & người nhận; lên lịch đúng 1 thông báo sau commit. |
| **400** | `INVALID_JOB_ID` | `job_id` không phải UUID hợp lệ. | `Mã phiếu (job_id) không đúng định dạng UUID.` | Giữ nguyên DB, không gửi thông báo. |
| **400** | `INVALID_REQUEST` | Thiếu `assignee_email`, JSON lỗi hoặc email sai định dạng (chặn `422` của FastAPI). | `Dữ liệu yêu cầu phân công không hợp lệ.` | Giữ nguyên DB, không gửi thông báo. |
| **401** | `UNAUTHORIZED` | Thiếu header `Authorization: Bearer ...`, JWT sai chữ ký hoặc hết hạn. | `Yêu cầu đăng nhập hoặc JWT không hợp lệ.` | Giữ nguyên DB, không gửi thông báo. |
| **403** | `FORBIDDEN` | Đã xác thực nhưng không phải vai trò `coordinator` (ví dụ kỹ thuật viên tự giao). | `Bạn không có quyền phân công phiếu sự cố.` | Giữ nguyên DB, không gửi thông báo. |
| **404** | `JOB_NOT_FOUND` | `job_id` là UUID hợp lệ nhưng không có phiếu tương ứng trong DB. | `Không tìm thấy phiếu sự cố.` | Giữ nguyên DB, không gửi thông báo. |
| **409** | `ASSIGNEE_NOT_TECHNICIAN` | Email hợp lệ nhưng không thuộc tài khoản kỹ thuật viên nào. | `Email người nhận không thuộc kỹ thuật viên.` | Giữ nguyên DB, không gửi thông báo. |
| **409** | `TECH_UNAVAILABLE` | Kỹ thuật viên tồn tại nhưng đang ở trạng thái `BUSY`. | `Kỹ thuật viên đang bận` | Giữ nguyên DB, không gửi thông báo. |
| **409** | `JOB_ALREADY_ASSIGNED` | Phiếu đã được phân công trước đó hoặc vừa bị yêu cầu đồng thời khác chiếm trước. | `Phiếu sự cố đã được phân công trước đó.` | Giữ nguyên DB, không gửi thông báo. |

> **Bất biến bắt buộc:** Mọi ca bị từ chối (`400`, `401`, `403`, `404`, `409`) đều phải giữ nguyên dữ liệu trong SQLite và không được tạo bất kỳ thông báo mới nào.

---

## 6. Thông báo nền đa kênh (Strategy & Factory — Thống nhất Tutorial 7)

- Chỉ được lên lịch qua `FastAPI BackgroundTasks` **sau khi** giao dịch cập nhật phiếu đã `COMMIT` thành công.
- `AssignJobService` giữ nguyên phụ thuộc vào giao diện `NotificationDispatcher` (không chứa nhánh chọn kênh) và chữ ký công khai `assign(actor, job_id, assignee_email, schedule_task) -> RepairJob`.
- Trong cùng giao dịch `BEGIN IMMEDIATE`, `SQLAlchemyJobRepository.assign_job_atomic` đọc cột `users.notification_channel` (`NULL` chuẩn hóa thành `in_app`) và trả kèm trong `RepairJob.assignee_notification_channel`; Service truyền giá trị kênh đã chốt này sang tác vụ nền (đổi kênh sau khi lên lịch không làm lệch kênh của sự kiện đã giao).
- Khi tác vụ nền chạy, `ChannelNotificationDispatcher` gọi `NotificationStrategyFactory.get_strategy(channel)` để chọn chiến lược gửi tương ứng:
  - Kênh `in_app` (hoặc tài khoản cũ `NULL`): `InAppNotificationStrategy` ghi bảng `notifications`, đọc qua `GET /notifications` (không tạo bản ghi email).
  - Kênh `email`: `EmailNotificationStrategy` ghi bảng `email_outbox` (hộp thư thử nghiệm cục bộ, không gửi ra ngoài) với tiêu đề `[A101] Phân công sự cố phòng <room>: <title>` và thân thư chuẩn, đọc qua `GET /notifications/emails` (không tạo tin nội bộ).
- Chống ghi trùng bằng khóa duy nhất theo sự kiện trên cả hai bảng: `event_key = "assign:<job_id>:<assignee_email>"` (ràng buộc `UNIQUE` trong SQLite; nếu trùng sự kiện thì bỏ qua an toàn).
- Kỹ thuật viên tự xem/đổi kênh của chính mình qua `GET /auth/me` và `PUT /users/{user_id}/notification-channel` (hoặc `PATCH /auth/me/notification-channel`) với body `{"notification_channel": "in_app" | "email"}`; mọi nỗ lực đổi kênh người khác trả `403 FORBIDDEN`, nhập kênh sai trả `400 INVALID_REQUEST` (không trả `422`).
- **Giới hạn đã biết:** Vì chạy bằng `BackgroundTasks` trong tiến trình, nếu tiến trình máy chủ bị tắt đột ngột ngay sau khi commit DB và trước khi tác vụ nền hoàn tất, thông báo có thể không được ghi. Chưa có cơ chế phục hồi (outbox worker độc lập) trong phiên bản demo này.

---

## 7. Ánh xạ kịch bản Gherkin (`features/assign_job.feature`)

| Kịch bản trong `features/assign_job.feature` | Mã HTTP & Mã lỗi |
| --- | --- |
| Điều phối viên phân công thành công phiếu A101 cho kỹ thuật viên An đang sẵn sàng | `200 OK` |
| Từ chối phân công khi kỹ thuật viên không sẵn sàng (BUSY) | `409 TECH_UNAVAILABLE` |
| Từ chối khi kỹ thuật viên cố gắng tự phân công phiếu | `403 FORBIDDEN` |
| Từ chối khi thiếu hoặc sai JWT xác thực | `401 UNAUTHORIZED` |
| Từ chối với mã 400 (không trả 422) khi thiếu hoặc sai định dạng dữ liệu yêu cầu | `400 INVALID_REQUEST` |
| Từ chối với mã 400 (không trả 422) khi `job_id` không phải UUID hợp lệ | `400 INVALID_JOB_ID` |
| Từ chối với mã 404 khi `job_id` là UUID hợp lệ nhưng không tồn tại | `404 JOB_NOT_FOUND` |
| Từ chối với mã 409 khi email người nhận không thuộc kỹ thuật viên | `409 ASSIGNEE_NOT_TECHNICIAN` |
| Từ chối với mã 409 khi phiếu đã được giao cho kỹ thuật viên khác trước đó | `409 JOB_ALREADY_ASSIGNED` |
| Chống giao trùng khi hai điều phối viên cùng phân công một phiếu đồng thời | `{200 OK, 409 JOB_ALREADY_ASSIGNED}` |
