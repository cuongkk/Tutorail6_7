# 03 — Báo cáo thẩm định yêu cầu (Requirements Audit)

> **Vai thực hiện:** Người thẩm định yêu cầu (độc lập với vai BA).  
> **Đối tượng thẩm định:** `docs/02-requirements.md` (bản nháp v1.0).  
> **Tuyên bố giới hạn:** Đây là bước tự thẩm định mô phỏng theo tiêu chuẩn chất lượng kỹ nghệ yêu cầu, **không thay thế biên bản phê duyệt (sign-off) của đại diện nhà trường, điều phối viên hay kỹ thuật viên thật**.

---

## 1. Bảng đánh giá theo 7 tiêu chí chất lượng

| Tiêu chí | Đánh giá | Mã yêu cầu liên quan | Lý do đánh giá chi tiết |
| --- | --- | --- | --- |
| **1. Tính đúng (Correctness)** | **Pass** | FR-01 → FR-09, NFR-01 → NFR-04 | Phản ánh đúng dữ kiện hồ sơ Phần 5 và ranh giới sản phẩm Phần 7: chỉ có 2 vai người dùng trong ứng dụng (`coordinator`, `technician`), tách rõ tính năng hiện tại với tính năng tương lai (`FR-08`, `FR-09`), ghi rõ NFR là giả định thiết kế. |
| **2. Rõ nghĩa (Unambiguity)** | **Partial** | FR-02, FR-04, FR-06 | `FR-04` mới ghi chung chung "xung đột nghiệp vụ trả 409" và "sai dữ liệu trả 400", chưa chỉ rõ các mã lỗi phân biệt nguyên nhân (`TECH_UNAVAILABLE`, `JOB_ALREADY_ASSIGNED`, `ASSIGNEE_NOT_TECHNICIAN`), chưa nêu yêu cầu chặn lỗi mặc định `422` của FastAPI và hỗ trợ email miền `.test`. `FR-02` chưa chốt tập giá trị hợp lệ của `priority` và kiểm tra chuỗi toàn khoảng trắng. |
| **3. Đầy đủ (Completeness)** | **Partial** | FR-04, FR-06 | `FR-04` chưa nêu bất biến bảo toàn dữ liệu ("mọi ca từ chối giữ nguyên trạng thái DB và không tạo thông báo mới") ngay trong câu yêu cầu. `FR-06` chưa nêu rõ giới hạn không bảo đảm giao tin nếu tiến trình dừng đột ngột trước khi tác vụ nền chạy, và chưa chỉ rõ trường dữ liệu tối thiểu của thông báo. |
| **4. Nhất quán (Consistency)** | **Pass** | FR-01 → FR-09, NFR-01 → NFR-04 | Không có mâu thuẫn giữa quyền truy cập (`FR-01`, `FR-03`, `FR-06`) và nghiệp vụ phân công (`FR-04`). Phạm vi hiện tại/tương lai thống nhất với `docs/01-interview.md` (A-04, A-05). |
| **5. Kiểm chứng được (Verifiability)** | **Pass** | FR-01 → FR-07, NFR-01 → NFR-04 | Toàn bộ yêu cầu phạm vi hiện tại đều gắn điều kiện kiểm tra quan sát được (mã HTTP, trạng thái DB qua kết nối mới, thông báo qua API, ngưỡng đo `p95`, `10/10` cặp đồng thời, `>= 19/20` trong `5s`). |
| **6. Truy vết được (Traceability)** | **Pass** | Toàn bộ bảng | Mỗi yêu cầu có mã định danh duy nhất (`FR-01..09`, `NFR-01..04`) và truy vết ngược về mã câu hỏi khảo sát (`Q-01..09`), mã giả định (`A-01..06`) và phần tài liệu gốc. |
| **7. Có ưu tiên (Prioritization)** | **Pass** | Toàn bộ bảng | Đã phân tầng ưu tiên rõ ràng `P0 (Must)`, `P1 (Should)`, `P2 (Could)` tương ứng với phạm vi hiện tại và tương lai. |

---

## 2. Ba rủi ro lớn nhất, phản ví dụ và bản viết lại

### Rủi ro 1 — Mơ hồ về hợp đồng lỗi `400`/`409` và bất biến dữ liệu khi từ chối (`FR-04`)
- **Mức độ:** Cao (ảnh hưởng trực tiếp hợp đồng API và trải nghiệm UI).
- **Phản ví dụ:**
  1. Điều phối viên gửi body thiếu `assignee_email` hoặc `job_id` không phải UUID; FastAPI mặc định trả `422 Unprocessable Entity` thay vì `400 Bad Request` theo hợp đồng.
  2. Hệ thống chỉ trả `409 Conflict` không kèm mã lỗi phân biệt: UI không biết do kỹ thuật viên đang `BUSY`, email không phải kỹ thuật viên, hay phiếu đã bị người khác giao trước đó.
  3. Lập trình viên lỡ lên lịch tác vụ thông báo trước khi kiểm tra xung đột khiến kỹ thuật viên nhận thông báo dù API trả `409`.
- **Trước khi sửa (`FR-04` v1.0):**
  > "Hệ thống phải cho phép điều phối viên phân công một phiếu đang ở trạng thái `unassigned` cho một kỹ thuật viên đang `AVAILABLE`, kiểm tra lại điều kiện tại thời điểm ghi và cập nhật `status = assigned` cùng `assignee_email` trong một giao dịch nguyên tử; nếu phiếu không tồn tại trả `404`, nếu thiếu quyền trả `403`, nếu sai dữ liệu trả `400`, nếu xung đột nghiệp vụ trả `409`."
- **Sau khi sửa (`FR-04` v1.1):**
  > "Hệ thống phải cho phép điều phối viên phân công một phiếu đang ở trạng thái `unassigned` (với `assignee_id` rỗng) cho một kỹ thuật viên có email hợp lệ (hỗ trợ miền thử nghiệm `.test`) đang ở trạng thái `AVAILABLE`, kiểm tra lại điều kiện tại thời điểm ghi và cập nhật `status = assigned` cùng người nhận trong một giao dịch nguyên tử. Mọi lỗi đầu vào (thiếu/sai trường hoặc `job_id` không phải UUID) phải trả HTTP `400` (không trả `422`); thiếu/sai JWT trả `401`; thiếu quyền trả `403`; UUID hợp lệ nhưng không có phiếu trả `404`; xung đột nghiệp vụ trả `409` kèm cấu trúc `{"code", "message"}` phân biệt rõ `ASSIGNEE_NOT_TECHNICIAN`, `TECH_UNAVAILABLE` và `JOB_ALREADY_ASSIGNED`. Trong mọi ca bị từ chối, dữ liệu phiếu phải giữ nguyên và không phát sinh thông báo mới."

### Rủi ro 2 — Thiếu ràng buộc miền giá trị và cắt khoảng trắng khi tạo phiếu (`FR-02`)
- **Mức độ:** Trung bình–Cao (gây dữ liệu rác trong DB và lỗi hiển thị bộ lọc).
- **Phản ví dụ:** Điều phối viên gửi `{"room": "   ", "title": " ", "description": "", "priority": "CRITICAL"}`. Nếu không chuẩn hóa và kiểm tra tập giá trị cho phép, hệ thống tạo phiếu rỗng tên phòng hoặc sai giá trị `priority`, làm hỏng bộ lọc và bảng ưu tiên trước giờ học.
- **Trước khi sửa (`FR-02` v1.0):**
  > "Hệ thống phải cho phép điều phối viên tạo phiếu sự cố mới với các trường bắt buộc `room`, `title`, `description`, `priority`, sinh định danh `job_id` dạng UUID và đặt trạng thái ban đầu là `unassigned` với `assignee_email` rỗng."
- **Sau khi sửa (`FR-02` v1.1):**
  > "Hệ thống phải cho phép điều phối viên tạo phiếu sự cố mới với các trường bắt buộc `room`, `title`, `description` (chuỗi khác rỗng sau khi loại khoảng trắng hai đầu) và `priority` thuộc tập `{low, medium, high, urgent}`, sinh định danh `job_id` dạng UUIDv4, đặt trạng thái ban đầu là `unassigned` và `assignee_email` là `null`; dữ liệu đầu vào không hợp lệ phải bị từ chối với HTTP `400` có mã lỗi cấu trúc."

### Rủi ro 3 — Thiếu ràng buộc chống trùng lặp và ranh giới độ tin cậy của tác vụ thông báo nền (`FR-06`)
- **Mức độ:** Trung bình–Cao (nguy cơ gửi trùng thông báo hoặc hiểu nhầm về bảo đảm giao tin khi máy chủ sập).
- **Phản ví dụ:**
  1. Tác vụ nền bị gọi lặp lại cho cùng một sự kiện phân công khiến hộp thư của An xuất hiện 2 bản ghi trùng cho cùng phiếu A101.
  2. Người vận hành hiểu nhầm từ câu chữ cũ rằng hệ thống bảo đảm 100% gửi thông báo ngay cả khi tiến trình máy chủ bị tắt đột ngột giữa lúc commit giao dịch và lúc `BackgroundTasks` chạy.
- **Trước khi sửa (`FR-06` v1.0):**
  > "Hệ thống phải tạo một thông báo nội bộ trong hộp thư của kỹ thuật viên được giao ngay sau khi giao dịch phân công commit thành công, đảm bảo chống ghi trùng theo sự kiện và chỉ cho phép người nhận đọc thông báo của chính mình."
- **Sau khi sửa (`FR-06` v1.1):**
  > "Hệ thống phải lên lịch tạo thông báo nội bộ (gồm `notification_id`, `job_id`, `recipient_email`, `message`, `event_key`, `created_at`) trong hộp thư của kỹ thuật viên được giao chỉ sau khi giao dịch phân công commit thành công; tác vụ nền mở phiên DB riêng, chống ghi trùng bằng ràng buộc duy nhất theo `event_key` (`assign:<job_id>:<recipient_email>`), và API hộp thư chỉ trả thông báo của chính người dùng đã xác thực. Ghi nhận rõ giới hạn kiến trúc bản đầu: vì dùng tác vụ nền trong tiến trình (`BackgroundTasks`) chưa có hàng đợi bền vững/outbox, hệ thống không khẳng định bảo đảm giao tin nếu tiến trình máy chủ dừng trước khi tác vụ nền hoàn tất."

---

## 3. Kết luận thẩm định & Hành động tiếp theo

- **Trạng thái sau cập nhật v1.1:** Toàn bộ 3 rủi ro lớn đã được cập nhật ngược vào `docs/02-requirements.md` (phiên bản v1.1). Cả 7 tiêu chí chất lượng đạt mức sẵn sàng cho bước xây dựng Backlog, Gherkin (`docs/04-backlog.md`, `features/assign_job.feature`) và Thiết kế kiến trúc (`docs/05-design.md`).
- **Điểm cần người dùng thật xác nhận trước khi đưa vào vận hành chính thức:** Tập giả định `A-01` đến `A-06` trong `docs/01-interview.md` (đặc biệt là `A-04` về việc kỹ thuật viên có được giữ đồng thời nhiều phiếu không và `A-06` về ngưỡng hiệu năng chính thức).
