# 02 — Đặc tả Yêu cầu Phần mềm (Hệ thống điều phối sự cố phòng học A101)

> **Vai thực hiện:** BA (Bản v1.1 — đã cập nhật sau thẩm định tại `docs/03-audit.md`).  
> **Lưu ý:** Các chỉ tiêu phi chức năng (NFR-01, NFR-02, NFR-03) là **giả định thiết kế** dùng cho bài tập và chỉ được công bố đạt khi có kết quả đo thực tế kèm cấu hình máy. Tự thẩm định không thay thế phê duyệt của người dùng thật.

---

## 1. Yêu cầu chức năng (Functional Requirements)

| Mã | Yêu cầu ("Hệ thống phải…") | Nguồn | Ưu tiên | Cách kiểm tra | Phạm vi |
| --- | --- | --- | --- | --- | --- |
| **FR-01** | Hệ thống phải xác thực người dùng bằng email và mật khẩu lưu dạng băm để cấp JWT hợp lệ, đồng thời kiểm soát quyền truy cập ở phía máy chủ cho đúng hai vai trò `coordinator` và `technician`. | Q-03, A-02, Phần 5 | P0 (Must) | Kiểm thử đăng nhập hợp lệ/sai mật khẩu, gọi API thiếu JWT (`401`) và kỹ thuật viên gọi endpoint chỉ dành cho điều phối viên (`403`). | Hiện tại |
| **FR-02** | Hệ thống phải cho phép điều phối viên tạo phiếu sự cố mới với các trường bắt buộc `room`, `title`, `description` (chuỗi khác rỗng sau khi loại khoảng trắng hai đầu) và `priority` thuộc tập `{low, medium, high, urgent}`, sinh định danh `job_id` dạng UUIDv4, đặt trạng thái ban đầu là `unassigned` và `assignee_email` là `null`; dữ liệu đầu vào không hợp lệ phải bị từ chối với HTTP `400` có mã lỗi cấu trúc. | Q-02, A-01, Phần 5, Audit R2 | P0 (Must) | Gọi `POST /jobs` bằng tài khoản điều phối viên với dữ liệu hợp lệ (`201`), chuỗi rỗng/khoảng trắng và `priority` sai (`400`); đọc lại từ SQLite để xác nhận bản ghi. | Hiện tại |
| **FR-03** | Hệ thống phải cho phép điều phối viên xem và lọc toàn bộ danh sách phiếu sự cố, còn kỹ thuật viên chỉ xem được các phiếu đã giao cho chính mình. | Q-03, Phần 5 | P0 (Must) | Gọi `GET /jobs` bằng tài khoản điều phối viên (thấy mọi phiếu) và tài khoản kỹ thuật viên An/Chi (chỉ thấy phiếu thuộc về mình, không thấy phiếu của người khác). | Hiện tại |
| **FR-04** | Hệ thống phải cho phép điều phối viên phân công một phiếu đang ở trạng thái `unassigned` (với `assignee_id` rỗng) cho một kỹ thuật viên có email hợp lệ (hỗ trợ miền thử nghiệm `.test`) đang ở trạng thái `AVAILABLE`, kiểm tra lại điều kiện tại thời điểm ghi và cập nhật `status = assigned` cùng người nhận trong một giao dịch nguyên tử. Mọi lỗi đầu vào (thiếu/sai trường hoặc `job_id` không phải UUID) phải trả HTTP `400` (không trả `422`); thiếu/sai JWT trả `401`; thiếu quyền trả `403`; UUID hợp lệ nhưng không có phiếu trả `404`; xung đột nghiệp vụ trả `409` kèm cấu trúc `{"code", "message"}` phân biệt rõ `ASSIGNEE_NOT_TECHNICIAN`, `TECH_UNAVAILABLE` và `JOB_ALREADY_ASSIGNED`. Trong mọi ca bị từ chối, dữ liệu phiếu phải giữ nguyên và không phát sinh thông báo mới. | Q-04, Q-05, Q-06, Phần 5 & 14, Audit R1 | P0 (Must) | Thực thi bộ kịch bản `features/assign_job.feature` (`200`, `400`, `401`, `403`, `404`, `409`), kiểm tra DB bằng kết nối mới và hộp thư thông báo trước/sau mỗi lượt. | Hiện tại |
| **FR-05** | Hệ thống phải lưu trữ bền vững dữ liệu người dùng, kỹ thuật viên, phiếu sự cố và thông báo trong cơ sở dữ liệu SQLite cục bộ sao cho dữ liệu phân công vẫn giữ nguyên sau khi tải lại trang hoặc khởi tạo kết nối mới. | Q-05, Q-07, Phần 1 & 5 | P0 (Must) | Giao phiếu A101 cho An, đóng phiên cũ, mở kết nối SQLite mới và tải lại trình duyệt để xác nhận `assignee_email = an@example.test` và `status = assigned`. | Hiện tại |
| **FR-06** | Hệ thống phải lên lịch tạo thông báo nội bộ (gồm `notification_id`, `job_id`, `recipient_email`, `message`, `event_key`, `created_at`) trong hộp thư của kỹ thuật viên được giao chỉ sau khi giao dịch phân công commit thành công; tác vụ nền mở phiên DB riêng, chống ghi trùng bằng ràng buộc duy nhất theo `event_key` (`assign:<job_id>:<recipient_email>`), và API hộp thư chỉ trả thông báo của chính người dùng đã xác thực. Ghi nhận rõ giới hạn kiến trúc bản đầu: vì dùng tác vụ nền trong tiến trình (`BackgroundTasks`) chưa có hàng đợi bền vững/outbox, hệ thống không khẳng định bảo đảm giao tin nếu tiến trình máy chủ dừng trước khi tác vụ nền hoàn tất. | Q-06, Q-07, Phần 5 & 12, Audit R3 | P0 (Must) | Sau khi phân công thành công, đọc `GET /notifications` bằng JWT của An (có đúng 1 thông báo mới cho phiếu A101) và JWT của Chi (không thấy thông báo của An); kiểm tra gọi lặp cùng `event_key` không tạo bản sao và mọi ca lỗi không tạo thông báo mới. | Hiện tại |
| **FR-07** | Hệ thống phải cung cấp giao diện web cùng nguồn hỗ trợ đăng nhập, lọc phiếu, tạo phiếu, chọn kỹ thuật viên, giao việc, xem hộp thư cá nhân, hiển thị hướng dẫn thử lại khi lỗi mạng và tự tải lại dữ liệu khi gặp mã `409`. | Q-04, Q-08, Phần 16 | P1 (Should) | Chạy luồng đầu-cuối trên trình duyệt cục bộ: giao A101 cho An, tải lại trang, chuyển sang phiên An xem hộp thư, mô phỏng lỗi `409` và mất mạng để kiểm tra phản hồi UI. | Hiện tại |
| **FR-08** | Hệ thống phải cho phép kỹ thuật viên xem lại danh sách phiếu đã đồng bộ gần nhất khi thiết bị mất kết nối mạng, trong khi vẫn chặn thao tác ghi ngoại tuyến. | Q-08, Phần 5 & 7 | P2 (Could) | Lưu vào backlog tương lai; kiểm thử bằng chế độ Offline trên trình duyệt khi triển khai. | Tương lai |
| **FR-09** | Hệ thống phải xuất báo cáo tổng hợp tình hình tiếp nhận và xử lý sự cố vào cuối ngày cho phòng thiết bị và đại diện nhà trường. | Q-01, Phần 5 & 7 | P2 (Could) | Lưu vào backlog tương lai; kiểm thử bằng đối chiếu số liệu phiếu trong ngày. | Tương lai |

---

## 2. Yêu cầu phi chức năng (Non-Functional Requirements — Giả định thiết kế)

| Mã | Loại | Yêu cầu đo được ("Hệ thống phải…") | Nguồn | Ưu tiên | Cách kiểm tra & Điều kiện xác minh | Phạm vi |
| --- | --- | --- | --- | --- | --- | --- |
| **NFR-01** | Hiệu năng | Hệ thống phải phản hồi đọc danh sách phiếu (`GET /jobs`) với phân vị `p95 <= 500 ms` trong điều kiện cơ sở dữ liệu có 100 phiếu sự cố, thực hiện 100 lần đọc sau giai đoạn làm nóng ở mức 5 yêu cầu đồng thời. | Q-09, A-06, Phần 8 (Giả định thiết kế) | P1 (Should) | Chạy kịch bản benchmark cục bộ trên DB 100 phiếu (warm-up trước, 100 request với concurrency = 5), đo latency từng request, tính `p95`, ghi rõ cấu hình CPU/RAM/OS trong `docs/06-review.md`. | Hiện tại |
| **NFR-02** | Toàn vẹn dữ liệu | Hệ thống phải đảm bảo khi có 2 yêu cầu phân công đồng thời nhắm vào cùng một phiếu chưa phân công, chỉ đúng 1 yêu cầu thành công (`200`) và yêu cầu còn lại bị từ chối (`409`), chỉ sinh đúng 1 bản ghi phân công và đúng 1 thông báo. | Q-05, A-06, Phần 8 (Giả định thiết kế) | P0 (Must) | Chạy 10 lần thử liên tiếp trên 10 phiếu mới; mỗi lần bắn 2 request đồng thời tới `POST /jobs/{job_id}/assign`; xác minh 10/10 cặp cho kết quả `{200, 409}`, 1 phân công và 1 thông báo. | Hiện tại |
| **NFR-03** | Độ trễ thông báo | Hệ thống phải làm cho thông báo phân công xuất hiện và đọc được qua API hộp thư của người nhận trong vòng `5 giây` kể từ thời điểm API phân công trả về HTTP `200`, đạt tối thiểu `19/20` lần thử hợp lệ. | Q-07, Q-09, A-06, Phần 8 (Giả định thiết kế) | P1 (Should) | Thực hiện 20 lần giao hợp lệ trên 20 phiếu mới; ngay khi nhận HTTP `200`, đo thời gian đến khi `GET /notifications` của người nhận trả về thông báo tương ứng; xác minh `>= 19/20` lần `<= 5.0 s`. | Hiện tại |
| **NFR-04** | Bảo mật cục bộ | Hệ thống phải lưu mật khẩu người dùng dưới dạng băm có muối (salted hash), đọc khóa ký JWT từ biến môi trường (`JWT_SECRET_KEY`) và không chứa bí mật thật trong mã nguồn kho lưu trữ. | A-02, Phần 16 | P0 (Must) | Kiểm tra mã nguồn và bảng `users` trong SQLite (không có mật khẩu dạng rõ); xác minh `.env` nằm trong `.gitignore` và chỉ có `.env.example` mẫu trong repo. | Hiện tại |

---

---

## 3. Lịch sử chỉnh sửa sau thẩm định

- **v1.0 → v1.1** (theo `docs/03-audit.md`): Làm rõ ràng buộc trường đầu vào của `FR-02`, chuẩn hóa mã lỗi `400`/`409` và bất biến dữ liệu/thông báo của `FR-04`, bổ sung cấu trúc thông báo, khóa chống trùng `event_key` và giới hạn độ tin cậy của `BackgroundTasks` trong `FR-06`.

*Bàn giao bản v1.1 sang lập Backlog & Gherkin (`docs/04-backlog.md`, `features/assign_job.feature`) và Kiến trúc sư (`docs/05-design.md`).*
