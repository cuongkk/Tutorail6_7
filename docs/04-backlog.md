# 04 — Product Backlog (Epics, User Stories & Acceptance Criteria)

> **Vai thực hiện:** BA (chuyển đổi từ `docs/02-requirements.md` v1.1).  
> **Phạm vi:** Bản demo A101 gồm 3 Epic triển khai hiện tại và 1 Epic định hướng tương lai.

---

## 1. Tổng quan 4 Epic

| Mã Epic | Tên Epic | Mục tiêu | Liên kết yêu cầu | Phạm vi |
| --- | --- | --- | --- | --- |
| **EP-01** | Xác thực & Phân quyền truy cập | Đảm bảo chỉ điều phối viên và kỹ thuật viên đã xác thực mới thao tác đúng thẩm quyền phía máy chủ. | FR-01, NFR-04 | Hiện tại |
| **EP-02** | **Vòng đời phiếu sự cố** | Quản lý đầy đủ việc tạo, tra cứu/lọc, phân công và xem phiếu được giao trước giờ học. | FR-02, FR-03, FR-04, FR-05, FR-07, NFR-01, NFR-02 | Hiện tại |
| **EP-03** | Thông báo đa kênh cho kỹ thuật viên | Gửi và hiển thị thông báo theo kênh cá nhân (`IN_APP` hoặc `EMAIL` cục bộ giả lập) ngay sau khi phân công commit thành công. | FR-06, FR-07, FR-10, NFR-03 | Hiện tại |
| **EP-04** | Chế độ ngoại tuyến & Báo cáo cuối ngày | Hỗ trợ xem phiếu khi mất sóng và tổng hợp báo cáo cuối ngày cho phòng thiết bị. | FR-08, FR-09 | Tương lai |

---

## 2. Chi tiết 4 User Story thuộc Epic EP-02: "Vòng đời phiếu sự cố"

### US-01 — Tạo phiếu sự cố mới
- **User Story:** Là **điều phối viên**, tôi muốn **tạo phiếu sự cố mới với phòng, tiêu đề, mô tả và mức ưu tiên** để **ghi nhận kịp thời yêu cầu sửa chữa do giảng viên báo qua nhóm chat**.
- **Liên kết yêu cầu:** `FR-01`, `FR-02`, `FR-05`, `FR-07`
- **Tiêu chí nghiệm thu (Acceptance Criteria):**
  1. Khi điều phối viên gửi đủ `room`, `title`, `description` (không rỗng sau khi trim) và `priority` thuộc `{low, medium, high, urgent}`, hệ thống trả HTTP `201`, sinh `job_id` dạng UUIDv4, đặt `status = "unassigned"` và `assignee_email = null`, lưu bền vững vào SQLite.
  2. Khi thiếu trường bắt buộc, chuỗi toàn khoảng trắng hoặc `priority` ngoài danh mục, hệ thống trả HTTP `400` với cấu trúc `{"code", "message"}` và không ghi bản ghi vào DB.
  3. Khi kỹ thuật viên gọi `POST /jobs`, hệ thống từ chối với HTTP `403` và không tạo phiếu.

### US-02 — Tra cứu và lọc danh sách phiếu sự cố
- **User Story:** Là **điều phối viên**, tôi muốn **xem toàn bộ danh sách phiếu và lọc theo trạng thái, mức ưu tiên hoặc từ khóa phòng/tiêu đề** để **nhanh chóng biết việc nào chưa có người nhận và ai đang xử lý**.
- **Liên kết yêu cầu:** `FR-01`, `FR-03`, `FR-05`, `FR-07`, `NFR-01`
- **Tiêu chí nghiệm thu (Acceptance Criteria):**
  1. Khi điều phối viên gọi `GET /jobs`, hệ thống trả về toàn bộ phiếu (gồm cả `unassigned` và `assigned`), có thể lọc theo `status`, `priority` và từ khóa tìm kiếm `q`.
  2. Trên dữ liệu demo 100 phiếu, tốc độ đọc danh sách đạt mục tiêu giả định thiết kế `p95 <= 500 ms` ở mức 5 yêu cầu đồng thời sau warm-up (`NFR-01`).
  3. Giao diện hiển thị rõ trạng thái từng phiếu, người đang phụ trách và danh sách kỹ thuật viên kèm trạng thái `AVAILABLE`/`BUSY`.

### US-03 — Phân công phiếu cho kỹ thuật viên sẵn sàng
- **User Story:** Là **điều phối viên**, tôi muốn **giao một phiếu chưa phân công cho một kỹ thuật viên đang ở trạng thái sẵn sàng** để **đảm bảo đúng người đến xử lý sự cố phòng học trước giờ giảng mà không bị giao trùng**.
- **Liên kết yêu cầu:** `FR-01`, `FR-04`, `FR-05`, `FR-06`, `FR-07`, `NFR-02`, `NFR-03`
- **Kịch bản Gherkin chi tiết:** `features/assign_job.feature`
- **Tiêu chí nghiệm thu (Acceptance Criteria):**
  1. Điều phối viên giao phiếu A101 (`11111111-1111-4111-8111-111111111111`) đang `unassigned` cho An (`an@example.test`, `AVAILABLE`) -> HTTP `200`, trả đúng `job_id`, `assignee_email`, `status = "assigned"`; tải lại trang hoặc đọc từ kết nối DB mới vẫn giữ nguyên `an@example.test`; hộp thư của An xuất hiện đúng 1 thông báo mới.
  2. Kỹ thuật viên gọi `POST /jobs/{job_id}/assign` (kể cả tự giao cho mình) -> HTTP `403`, không đổi dữ liệu, không tạo thông báo.
  3. Thiếu/sai payload hoặc `job_id` sai định dạng UUID -> HTTP `400` (không trả `422`); thiếu/sai JWT -> HTTP `401`; UUID hợp lệ nhưng không có phiếu -> HTTP `404`.
  4. Email không phải kỹ thuật viên (`ASSIGNEE_NOT_TECHNICIAN`), kỹ thuật viên đang `BUSY` (`TECH_UNAVAILABLE`), hoặc phiếu đã được giao (`JOB_ALREADY_ASSIGNED`) -> HTTP `409`, giữ nguyên dữ liệu, không gửi thông báo; giao diện tự tải lại dữ liệu trước khi cho chọn tiếp.
  5. Hai yêu cầu đồng thời vào cùng phiếu chưa giao -> đúng 1 yêu cầu `200` và 1 yêu cầu `409`, chỉ có 1 phân công và 1 thông báo (`NFR-02`).

### US-04 — Xem phiếu được giao và hộp thư cá nhân của kỹ thuật viên
- **User Story:** Là **kỹ thuật viên**, tôi muốn **chỉ xem các phiếu được giao cho chính mình và hộp thư thông báo cá nhân** để **tập trung di chuyển đến đúng phòng học cần hỗ trợ mà không bị nhiễu bởi công việc của người khác**.
- **Liên kết yêu cầu:** `FR-01`, `FR-03`, `FR-05`, `FR-06`, `FR-07`, `NFR-03`
- **Tiêu chí nghiệm thu (Acceptance Criteria):**
  1. Khi An đăng nhập và gọi `GET /jobs`, hệ thống chỉ trả về các phiếu có `assignee_email = "an@example.test"`; An không thấy phiếu chưa giao hay phiếu đã giao cho Chi.
  2. Khi Chi đăng nhập sau khi A101 đã giao cho An, Chi không thấy phiếu A101 trong danh sách phiếu cũng như không thấy thông báo A101 trong hộp thư của Chi.
  3. Khi An mở hộp thư (`GET /notifications` hoặc giao diện), thông báo mới cho phiếu A101 hiển thị trong vòng `5 giây` kể từ HTTP `200` (`NFR-03`), và giao diện không hiển thị hay cho phép thao tác giao việc; nếu gọi API lỗi mạng, giao diện hiển thị hướng dẫn thử lại.

---

## 3. Hạng mục hỗ trợ & Phạm vi tương lai

| Mã Story | Epic | Tóm tắt | Liên kết | Phạm vi |
| --- | --- | --- | --- | --- |
| **US-05** | EP-01 | Đăng nhập cục bộ cấp JWT và khởi tạo dữ liệu mẫu idempotent + lệnh reset có xác nhận. | FR-01, FR-05, NFR-04 | Hiện tại |
| **US-06** | EP-03 | Tác vụ nền ghi hộp thư nội bộ chống trùng lặp theo `event_key` sau commit DB. | FR-06, NFR-03 | Hiện tại |
| **US-09** | EP-03 | Kỹ thuật viên tự chọn kênh nhận thông báo (`IN_APP` hoặc `EMAIL` cục bộ giả lập) trong hồ sơ; mỗi lần giao gửi đúng 1 tin qua kênh người nhận nhờ Strategy/Factory. | FR-10, FR-06, NFR-02 | Hiện tại (Tutorial 7) |
| **US-07** | EP-04 | Xem danh sách phiếu đã đồng bộ khi ngoại tuyến (read-only cache). | FR-08 | Tương lai |
| **US-08** | EP-04 | Xuất báo cáo tổng hợp sự cố cuối ngày cho phòng thiết bị. | FR-09 | Tương lai |
