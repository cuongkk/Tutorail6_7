# Kịch Bản Trình Bày Ngoại Tuyến — Người 5 (15 Phút: Phần 7 & Phần 8)

> **Mục tiêu:** Trình bày trọn vẹn kết quả **Tutorial 7 (Kiểm thử, Bảo trì & Mở rộng kênh nhận tin trên A101)** bằng hồ sơ ngoại tuyến (`BAO_CAO.html` / `BAO_CAO.md` và các tệp bằng chứng trong `docs/tutorial7/runs/20261218-1540/`). **Không cần chạy máy chủ hay gõ lệnh trực tiếp trên lớp.**

---

## 1. Phân bổ thời gian gợi ý (15 phút)

| Khung giờ | Nội dung trình bày | Tài liệu / Mục cần mở trên màn hình | Ý chính cần nói |
| --- | --- | --- | --- |
| **00:00 – 02:00** *(2 phút)* | **Mở đầu & Mốc kế thừa Tutorial 6** | Mở `BAO_CAO.html` → Mục 1 (*Bối cảnh & Mốc ban đầu*) | - Nhấn mạnh kế thừa nguyên trạng repo `a101-helpdesk` (commit `09ec1fa`), giữ nguyên 18 test cũ (`93%` coverage, `ruff` 0 lỗi).<br>- Nêu 4 điểm lệch nhỏ phát hiện khi đối chiếu đặc tả với mã thật (`D-01..D-04`, nổi bật là `D-02`: thứ tự kiểm tra trong `assign.mmd` lệch `spec_assign_job.md`). |
| **02:00 – 05:30** *(3.5 phút)* | **Phần 7 (Hoạt động 1): AI sinh test, Đánh giá 4 tiêu chí & Độ bao phủ** | Mở `BAO_CAO.html` → Mục 2–4 (*Bộ test đầu tiên, Đánh giá & Độ bao phủ*) | - Chỉ ra cách tách tầng kiểm thử: `test_job_service.py` dùng `MagicMock(spec=...)` kiểm ngoại lệ nghiệp vụ, `test_job_router.py` kiểm mã HTTP `200/400/401/403/404/409` (không bao giờ `422`).<br>- **Điểm nhấn học thuật:** Lần đầu `job_service.py` phủ **`62%`** (`40` lệnh, thiếu `15` dòng thuộc `JobManagementService`). Sau khi siết assertion (bắt buộc thứ tự `repo -> schedule_task`, cấm gọi đồng bộ `dispatch_assignment`), tỷ lệ **vẫn là `62%`** vì nhóm **chủ động không viết thay 8 ca biên của sinh viên** — chứng minh *coverage cao không đồng nghĩa assertion chặt*. |
| **05:30 – 09:00** *(3.5 phút)* | **Phần 8a (Hoạt động 2 — Gỡ lỗi): Kiểm chứng DB thật & Lỗi mô phỏng** | Mở `BAO_CAO.html` → Mục 5–6 (*Đối chiếu dữ liệu & Bản sửa Lỗi mô phỏng*) + `04-fix/simulated-bug.diff` | - Giải thích vì sao phải đọc SQLite qua kết nối `sqlite3` thô mới (tránh ORM cache) và tách bằng chứng **"đã lên lịch"** khỏi **"đã ghi vào hộp thư"**.<br>- Khẳng định trung thực: **repo gốc đã lưu đúng**; nhóm thực hiện **Lỗi mô phỏng** chỉ trên bản sao tạm độc lập (bỏ `SET status = :new_status` trong `UPDATE`).<br>- **Khoảnh khắc "Aha!":** Cho lớp thấy bảng kết quả trước sửa: **`6/6` unit test dùng mock VẪN PASS**, chỉ **`test_persistence_integration.py` FAIL** (`API='assigned'` vs `SQLite='unassigned'`). Sau sửa tối thiểu đạt `30/30`. |
| **09:00 – 12:30** *(3.5 phút)* | **Phần 8b (Hoạt động 2 — Mở rộng): Strategy/Factory, OCP/DIP & Migration** | Mở `BAO_CAO.html` → Mục 7 (*Phân tích tác động & Thiết kế mới*) + so sánh sơ đồ `diagrams-before/classes.mmd` vs `diagrams-after/classes.mmd` | - Phân tích tác hại nếu nhồi `if preference == "EMAIL"` vào `AssignJobService.assign` (vi phạm OCP & DIP, phình phụ thuộc, dễ gây hồi quy).<br>- Giới thiệu kiến trúc mới: `NotificationStrategy` (`strategy.py`), `get_notification_strategy` + `PreferenceNotificationStrategy` (`factory.py`) nằm **ngoài `AssignJobService`**, giữ nguyên chữ ký `assign`, `0` nhánh chọn kênh trong Service.<br>- Nêu cơ chế migration tự động trong `init_db()` bảo toàn DB Tutorial 6 (tài khoản cũ mặc định `IN_APP`) và bảng `email_outbox` cục bộ (không dùng SMTP thật). |
| **12:30 – 14:30** *(2 phút)* | **Hồi quy, Tranh chấp đồng thời thật & Giới hạn còn lại** | Mở `BAO_CAO.html` → Mục 8 (*Kết quả Hồi quy & Giới hạn*) | - Trình bày bằng chứng hồi quy: `IN_APP` (1 tin nội bộ, 0 email), `EMAIL` (lưu + tải lại + 1 thư cục bộ, 0 tin nội bộ), hai KTV liên tiếp (Chi `EMAIL`, An `IN_APP`), chặn đổi kênh người khác (`403`) & kênh sai (`400`), và **10 cặp đồng thời thật** (`threading.Barrier`) hỗn hợp 2 kênh.<br>- Phân biệt rõ thử xung đột bằng mock (`side_effect`) với tranh chấp 2 luồng thật trên SQLite WAL + `BEGIN IMMEDIATE`.<br>- Nêu thẳng giới hạn còn lại: giao diện chọn kênh mới (`index.html`/`app.js`) đã cài đặt đầy đủ nhưng cần kiểm thử thêm trên trình duyệt thật; `BackgroundTasks` chưa có outbox worker. |
| **14:30 – 15:00** *(0.5 phút)* | **Kết luận & Đặt câu hỏi mở** | Mở `PHIEU_REVIEW.md` → Mục 3 | - Chốt thông điệp chính của Tutorial 7 và đặt 2 câu hỏi kiểm tra hiểu biết cho lớp/giảng viên. |

---

## 2. Hai câu hỏi kết luận (dùng tương tác cuối bài)

1. **Về chiến lược kiểm thử:** *"Nếu một dự án có độ bao phủ Unit Test 95–100% nhờ dùng `MagicMock`, liệu đội ngũ có thể yên tâm rằng dữ liệu luôn được lưu đúng xuống database không? Cần thêm lớp kiểm thử nào để bịt lỗ hổng đó?"*
2. **Về thiết kế tiến hóa (OCP/DIP):** *"Với kiến trúc hiện tại của A101, nếu tuần sau trường yêu cầu thêm kênh **`SMS`** cho các sự cố khẩn cấp, chúng ta phải đụng vào mấy tệp và có cần sửa một dòng nào trong `AssignJobService.assign` không?"*

---

## 3. Lưu ý nhanh cho Người 5 khi thuyết trình
- Luôn tách bạch **4 loại dữ kiện** khi nói: *(1) kết quả gốc Tutorial 6*, *(2) lỗi mô phỏng trên bản sao tạm*, *(3) mã đã sửa/mở rộng trên repo thật*, và *(4) giới hạn chưa chạy/dành cho sinh viên*.
- Không tuyên bố đã gửi email thật qua SMTP — nhấn mạnh `email_outbox` là hộp thư giả lập cục bộ trong SQLite.
- Nếu giảng viên hỏi chi tiết mã, mở trực tiếp `src/notification/strategy.py`, `src/notification/factory.py`, và `src/service/job_service.py` (dòng 36–71) để chứng minh `AssignJobService.assign` không hề có nhánh chọn kênh.
