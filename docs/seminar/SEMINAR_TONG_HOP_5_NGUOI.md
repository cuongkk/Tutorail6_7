# Nội Dung Seminar Thống Nhất — Tutorial 7 (5 Thành Viên • 40 Phút)

> **Chủ đề:** *The AI-Assisted SDLC: From Code to Well-Tested & Maintainable App* (Bối cảnh: **A101 Helpdesk**)  
> **Câu hỏi trung tâm toàn buổi:** *"Nếu tất cả kiểm thử đơn vị (unit test) đều đạt, làm sao biết hệ thống đã lưu đúng người nhận và trạng thái của phiếu?"*  
> **Hình thức tổ chức:** **Trình bày trọn bộ lý thuyết, thiết kế và số liệu đã xác minh trước (Người 1 → Người 4, 25 phút); phần Demo của Người 5 (15 phút) chỉ SHOW trực tiếp sản phẩm, output thật và bằng chứng đã chốt** — không thao tác lập trình hay debug trực tiếp trên lớp.  
> **Bản trình chiếu mở trực tiếp trên trình duyệt:** [`SLIDE_SEMINAR_A101.html`](SLIDE_SEMINAR_A101.html)

---

## Tổng quan phân bổ 40 phút & 16 Slide

| Thành viên | Phần | Thời lượng | Slide phụ trách | Trọng tâm trình bày |
| --- | --- | --- | --- | --- |
| **Người 1** | Phần 1 & 2 | **6 phút** | Slide 1 – 4 | Bài toán A101, 2 điểm quan sát (A vs. B), ma trận R1–R8, Prompt sinh test AI. |
| **Người 2** | Phần 3 & 4 | **7 phút** | Slide 5 – 7 | Đánh giá test AI theo 4 tiêu chí, ví dụ Trước/Sau, đọc Branch Coverage & phân biệt đặc tả thiếu vs. AI bỏ sót. |
| **Người 3** | Phần 5 & 6A | **7 phút** | Slide 8 – 10 | Chẩn đoán lỗi lưu DB (bản lỗi mô phỏng thiếu `COMMIT`), 3 giả thuyết H1–H3, bảng tác động 8 thành phần cho kênh `email`. |
| **Người 4** | Phần 6B | **5 phút** | Slide 11 – 13 | Thiết kế Strategy + Factory + DI (`AssignJobService → ChannelNotificationDispatcher → NotificationStrategyFactory → Strategy`), OCP/DIP, ma trận hồi quy 4 ca. |
| **Người 5** | Phần 7 & 8 | **15 phút** | Slide 14 – 16 | **Show-only Demo** 5 chặng (UI A101, kết quả test AI & coverage, bằng chứng lỗi mô phỏng vs. bản sửa, code Strategy/Factory & kết quả `46/46 passed`) + Kết luận & Thảo luận lớp. |

---

## NGƯỜI 1 — Phần 1 & 2: Từ Yêu Cầu Đến Bộ Kiểm Thử (6 phút • Slide 1–4)

### Slide 1 — Trang bìa & Câu hỏi mở đầu
- **Hiển thị trên slide:** Tên đề tài Tutorial 7, bối cảnh A101 Helpdesk (kế thừa Tutorial 6: FastAPI + SQLAlchemy + SQLite WAL + JWT), câu hỏi dẫn dắt: *"Nếu tất cả unit test đều PASS, làm sao chắc chắn phiếu A101 đã được lưu đúng người nhận và trạng thái trong database?"*
- **Lời thoại (1 phút):** Giới thiệu bối cảnh phòng học A101: trước giờ học, máy chiếu phòng A101 mất tín hiệu (`11111111-...`). Điều phối viên (`coord1@example.test`) cần giao cho kỹ thuật viên sẵn sàng (`An` `AVAILABLE`, trong khi `Bình` đang `BUSY` và `Chi` đã nhận phiếu C302). Đặt câu hỏi trung tâm cho lớp dự đoán trước khi đi vào chi tiết.

### Slide 2 — Luồng phân công A101 & Hai điểm quan sát (A vs. B)
- **Hiển thị trên slide:** Sơ đồ luồng `UI → POST /jobs/{id}/assign → AssignJobService.assign → SQLAlchemyJobRepository.assign_job_atomic → SQLite (BEGIN IMMEDIATE)` đánh dấu nổi bật:
  - **QUAN SÁT A:** Phản hồi HTTP `200` + JSON `{job_id, assignee_email, status: "assigned"}`.
  - **QUAN SÁT B:** Đọc lại bảng `repair_jobs` (`status`, `assignee_id`, `assignee_email`) bằng **một kết nối SQLite hoàn toàn mới** sau khi giao dịch kết thúc, cùng hộp thư của An.
- **Lời thoại (1.5 phút):** Giải thích 5 điều kiện kết luận giao cho An thành công. Nhấn mạnh ánh xạ thuật ngữ từ Tutorial 7 sang A101 (`manager → coordinator`, `update_assignee → assign_job_atomic`). Chốt ý: *Mock repository chỉ kiểm tra lời gọi, không chứng minh SQL UPDATE hay COMMIT đã xảy ra.*

### Slide 3 — Ma trận quy tắc nghiệp vụ R1–R8 & Đối chiếu quy tắc R5
- **Hiển thị trên slide:** Bảng 8 quy tắc **R1–R8** (tách rõ ngoại lệ tầng Service và mã HTTP tầng API):
  - `R1`: Chỉ `coordinator` được giao (`ForbiddenError` / `403 FORBIDDEN`)
  - `R2`: Phiếu phải tồn tại (`JobNotFoundError` / `404 JOB_NOT_FOUND`)
  - `R3`: Phiếu chưa được giao (`JobAlreadyAssignedError` / `409 JOB_ALREADY_ASSIGNED`)
  - `R4`: Email phải là kỹ thuật viên (`AssigneeNotTechnicianError` / `409 ASSIGNEE_NOT_TECHNICIAN`)
  - `R5`: Kỹ thuật viên phải `AVAILABLE` (`TechnicianUnavailableError` / `409 TECH_UNAVAILABLE` — `"Kỹ thuật viên đang bận"`)
  - `R6`: Payload & UUID hợp lệ (`400 INVALID_REQUEST` / `INVALID_JOB_ID`, **không trả `422`**)
  - `R7`: Cập nhật nguyên tử khi tranh chấp (`{200, 409}`)
  - `R8`: Thông báo chỉ lên lịch đúng 1 lần **sau khi** giao thành công; mọi ca lỗi không được gửi tin.
- **Lời thoại (1.5 phút):** Lấy **R5 (Bình `BUSY`)** làm ví dụ đối chiếu từ đặc tả → mã thật (`job_repository.py:248`) → test (`test_409_technician_unavailable_busy`). Khẳng định: con người phải đọc đặc tả trước khi tin vào test do AI viết.

### Slide 4 — Cách tổ chức pytest, Prompt chuẩn & Câu hỏi thảo luận 1
- **Hiển thị trên slide:** Cấu trúc `fixture` cô lập (`tmp_path`, `MagicMock(spec=JobRepository)`, `MagicMock(spec=NotificationDispatcher)`), hộp Prompt chuẩn Activity 1 Step 1 (yêu cầu rõ vai trò `UserRole.COORDINATOR`, bảng ánh xạ `rule → test name → assertion`, cấm assertion yếu như `is not None` hay `assert_called()`), bảng **AI hỗ trợ gì vs. Con người kiểm tra gì**.
- **Lời thoại (2 phút):** Giải thích nguyên tắc cô lập fixture và tách unit test khỏi integration test. Đặt **Câu hỏi thảo luận 1:** *"Nếu AI chỉ đọc mã nguồn để sinh kiểm thử, điều gì giúp nhóm phát hiện quy tắc nghiệp vụ bị bỏ quên?"* (Chốt nhanh: lập ma trận R1–R8 từ đặc tả trước khi xem mã). Chuyển tiếp sang Người 2.

---

## NGƯỜI 2 — Phần 3 & 4: Đánh Giá Chất Lượng & Độ Bao Phủ Kiểm Thử (7 phút • Slide 5–7)

### Slide 5 — Đánh giá bộ test AI sinh theo 4 tiêu chí
- **Hiển thị trên slide:** Bảng 4 tiêu chí đối chiếu trên bộ unit test ban đầu (`tests/test_unit_service.py` — 3 ca nền Tutorial 6):
  1. **Độ chặt assertion:** Happy path chưa assert trực tiếp `updated.assignee_id == "tech-an"` và chưa khóa thứ tự `repo → schedule_task`.
  2. **Ca biên & ngoại lệ:** Mới có 2 ca lỗi (`ForbiddenError`, `TechnicianUnavailableError`); thiếu unit test cho `404`, `409` khác, nhánh `assignee_id is None` và toàn bộ `JobManagementService`.
  3. **Kiểm tra thông báo:** Ca kỹ thuật viên tự giao quên kiểm tra `assert dispatcher.calls == []`; cần khẳng định không gọi đồng bộ trước khi tác vụ nền chạy.
  4. **Tính độc lập:** Dùng fixture mới cho mỗi ca, không chia sẻ mutable object giữa các test.
- **Lời thoại (2 phút):** Nhấn mạnh vấn đề: test chạy xanh rất nhanh không có nghĩa là test tốt. Trình bày 4 tiêu chí chấm test AI sinh.

### Slide 6 — Ví dụ Trước vs. Sau khi siết assertion
- **Hiển thị trên slide:** Hai cột mã đặt cạnh nhau:
  - **TRƯỚC (Assertion yếu — dễ lọt lỗi):** chỉ kiểm `assert updated.status == JobStatus.ASSIGNED` và `assert len(scheduled) == 1` → nếu gán nhầm người hoặc thiếu `assignee_id`, test vẫn PASS.
  - **SAU (Đã siết chặt trong `test_unit_service.py` & `test_job_service.py`):** kiểm tra đầy đủ `updated.status`, `updated.assignee_id`, `updated.assignee_email`, `call_order == ["repo.assign_job_atomic", "schedule_task"]`, `dispatcher.dispatch_assignment.assert_not_called()` trước khi chạy callback, và `dispatcher.calls == [(job_id, ...)]` sau khi chạy callback.
- **Lời thoại (2 phút):** Chỉ trực tiếp vào sự khác biệt giữa hai đoạn mã. Liên hệ sang bản mã thống nhất hiện tại: `tests/test_unit_service.py` và `tests/test_job_service.py` đều đã siết đủ các điều kiện này.

### Slide 7 — Đọc báo cáo độ phủ (Line vs. Branch vs. Assertion) & Câu hỏi 2
- **Hiển thị trên slide:** Phân biệt 3 khái niệm (Line coverage, Branch coverage `--cov-branch`, Assertion quality) + bảng số liệu đo thật trên `src/service/job_service.py`:
  - **Bản nền Tutorial 6 (`test_unit_service.py`, 3 ca):** `56%` (`40 Stmts, 15 Miss, 10 Branch, 1 BrPart` — thiếu nhánh `54→62` và `JobManagementService`); toàn bộ 18 test: `94%` (còn thiếu nhánh `54→62` và dòng `88`).
  - **Bản thống nhất Tutorial 7 (`test_job_service.py`, 6 ca):** `52%` (`44 Stmts, 18 Miss, 12 Branch, 1 BrPart` — `AssignJobService` phủ 100% lệnh, chủ động chừa `JobManagementService` cho phần tự viết); toàn bộ non-NFR (`43 ca`): **`95%`** trên `job_service.py` (còn nhánh phòng thủ `57→66` và dòng `92`), **`91%` branch+line toàn dự án**.
  - Phân biệt rõ **Đặc tả thiếu** (nhánh `assignee_id is None`, ranh giới chuỗi rỗng giữa `schemas.py` và `job_service.py`) vs. **AI bỏ sót** (các mã lỗi đã nêu rõ trong đặc tả).
- **Lời thoại (3 phút):** Nhấn mạnh bài học cốt lõi: *Độ phủ cao chỉ là điều kiện cần — chất lượng nằm ở assertion chặt và ca biên đầy đủ.* Đặt **Câu hỏi thảo luận 2:** *"Một dòng mã đã chạy đủ để chứng minh nó tính đúng kết quả chưa?"* Chuyển tiếp sang Người 3.

---

## NGƯỜI 3 — Phần 5 & 6A: Chẩn Đoán Lỗi Lưu Dữ Liệu & Phân Tích Tác Động (7 phút • Slide 8–10)

### Slide 8 — Hai luồng kiểm thử: Mock vs. SQLite thật (Bản lỗi mô phỏng)
- **Hiển thị trên slide:** Sơ đồ 2 luồng đối xứng:
  - **Luồng A (Unit Test + Mock/Fake):** `pytest → AssignJobService.assign → Fake/Mock Repo → RepairJob(assigned trong bộ nhớ)` → **`9/9` unit test PASS** (không câu SQL `UPDATE`/`COMMIT` nào được chạy!).
  - **Luồng B (Integration Test + SQLite thật):** `TestClient POST /assign → AssignJobService → SQLAlchemyJobRepository → SQLite thật → Kết nối sqlite3 mới đọc lại` → **Bắt trúng lỗi!**
- **Lời thoại (2 phút):** Làm rõ tính trung thực kỹ thuật: repo A101 gốc (`18/18` test, `93%`) **không có lỗi này**, nên nhóm dùng bản sao riêng áp `simulated_bug_no_commit.patch` (gắn nhãn **"Lỗi mô phỏng"** — thiếu `COMMIT` trong `assign_job_atomic`). Khi bật lỗi mô phỏng: API vẫn trả `200 assigned`, hộp thư An thậm chí đã nhận thông báo ma, nhưng kết nối SQLite mới đọc lại thấy phiếu vẫn `unassigned`!

### Slide 9 — Bốn bước điều tra & Loại trừ 3 giả thuyết (H1–H3)
- **Hiển thị trên slide:** Bảng 4 bước điều tra (*Tái hiện → Khoanh vùng → Kiểm chứng → Sửa tối thiểu & chạy lại*) và bảng 3 giả thuyết:
  - `H1 (Service không gọi Repo)` → **Loại** (unit test khẳng định `repo.called_with == (job_id, email)`).
  - `H2 (Dữ liệu test bẩn / phiếu đã giao sẵn)` → **Loại** (test tích hợp khẳng định điều kiện đầu `("unassigned", None, None)` trên DB tạm riêng).
  - `H3 (Repository thật không COMMIT)` → **Xác minh đúng nguyên nhân** (`git apply -R simulated_bug_no_commit.patch` khôi phục giao dịch commit → toàn bộ test tích hợp đạt trở lại).
- **Lời thoại (2 phút):** Nhấn mạnh bài học: *Mock xác nhận lời gọi hàm, không xác nhận dữ liệu đã nằm trên đĩa; "Commit rồi mới thông báo" chỉ đúng khi COMMIT thực sự xảy ra.* Đặt **Câu hỏi thảo luận 3:** *"Khi kiểm thử tích hợp thất bại, bằng chứng nào giúp phân biệt lỗi dữ liệu kiểm thử với lỗi chương trình?"*

### Slide 10 — Phần 6A: Phân tích tác động khi thêm kênh `email` (8 thành phần)
- **Hiển thị trên slide:** Bảng rút gọn 8 thành phần bị ảnh hưởng khi thêm tùy chọn `notification_channel` (`in_app` / `email`):
  1. Hồ sơ & Schema (`models.py`, `repair_job.py`, `schemas.py`): thêm `notification_channel` (`NULL` cho tài khoản cũ → đọc thành `in_app`).
  2. Dữ liệu cũ (`database.py`): `create_all()` không tự thêm cột vào DB cũ → phải chạy `ALTER TABLE users ADD COLUMN notification_channel VARCHAR(32)` an toàn.
  3. Đọc tùy chọn trong giao dịch (`job_repository.py`): đọc `notification_channel` ngay trong `assign_job_atomic()` để tránh lệch nếu kỹ thuật viên đổi kênh ngay trước lúc gửi nền.
  4. Bộ gửi & Hộp thư (`notification/*`, `email_outbox`): hộp thư email thử nghiệm cục bộ trong SQLite, không gửi ra ngoài; giữ `event_key = assign:<job_id>:<email>`.
  5. Hàm `assign` (`job_service.py`): **cấm nhồi nhánh `if/elif` chọn kênh vào `assign`** (nêu 4 hậu quả vi phạm **OCP** & **DIP**).
  6. API & UI (`auth_router.py`, `notification_router.py`, `static/*`): kỹ thuật viên chỉ đổi kênh của chính mình (`403` nếu đổi của người khác, `400` nếu nhập kênh sai).
  7. Hợp đồng (`spec_assign_job.md`) & 8. Bộ kiểm thử hiện có.
- **Lời thoại (3 phút):** Chốt 4 quy tắc bất biến cho tài khoản cũ (`NULL → in_app`, kênh lạ → `400`, lỗi phân công → không gửi kênh nào, email dùng hộp thư thử nghiệm cục bộ) và bàn giao thiết kế sang Người 4.

---

## NGƯỜI 4 — Phần 6B: Thiết Kế Strategy Pattern & Ma Trận Hồi Quy (5 phút • Slide 11–13)

### Slide 11 — Luồng hiện trạng vs. Kiến trúc Strategy + Factory + DI
- **Hiển thị trên slide:** Sơ đồ kiến trúc thống nhất (Hình 2 Người 4, khớp 100% mã nguồn hiện hành):
  - `create_app()` khởi tạo `InAppNotificationStrategy` (`notifications`) và `EmailNotificationStrategy` (`email_outbox`) → đăng ký `in_app` và `email` vào `NotificationStrategyFactory` → tiêm Factory vào `ChannelNotificationDispatcher` → tiêm vào `AssignJobService`.
  - Trong giao dịch `BEGIN IMMEDIATE`, `assign_job_atomic()` chốt trạng thái + đọc `notification_channel` (`NULL → in_app`) → trả kèm trong `RepairJob.assignee_notification_channel`.
  - Sau `COMMIT`, `AssignJobService.assign()` truyền kênh đã chốt vào `BackgroundTasks` (chữ ký `assign(actor, job_id, assignee_email, schedule_task) -> RepairJob` **giữ nguyên**, **0 nhánh `if`**).
  - Khi tác vụ nền chạy, `ChannelNotificationDispatcher` gọi `NotificationStrategyFactory.get_strategy(channel)` rồi gọi `strategy.send(recipient, message)`.
- **Lời thoại (2 phút):** Giải thích rõ **DIP** (`Service → NotificationDispatcher`, `Dispatcher → NotificationStrategy`, `create_app()` lắp triển khai cụ thể) và **OCP** (thêm kênh thứ ba như `sms` chỉ cần tạo `SmsNotificationStrategy` và gọi `factory.register("sms", ...)` — không sửa 1 dòng nào trong `AssignJobService`).

### Slide 12 — Hợp đồng API & Chuẩn Email đã chốt cùng nhóm
- **Hiển thị trên slide:**
  - `GET /auth/me` → trả kèm `"notification_channel": "in_app" | "email"` (mặc định `"in_app"` nếu DB là `NULL`).
  - `PUT /users/{user_id}/notification-channel` & `PATCH /auth/me/notification-channel` → `{"notification_channel": "in_app" | "email"}`; đổi của người khác → `403 FORBIDDEN`; nhập kênh sai → `400 INVALID_REQUEST`.
  - `GET /notifications/emails` → đọc hộp thư email cục bộ của đúng người dùng đã xác thực.
  - Chuẩn Email thử nghiệm: tiêu đề `[A101] Phân công sự cố phòng <room>: <title>`, thân thư giống chuẩn in-app, khóa chống trùng `event_key = "assign:<job_id>:<email>"`.
- **Lời thoại (1.5 phút):** Xác nhận mọi điểm "chờ nhóm chốt" ở giai đoạn thiết kế nay đã được khóa chặt thành hợp đồng thống nhất trong mã và kiểm thử.

### Slide 13 — Ma trận kiểm thử hồi quy 4 ca + Ca nâng cao & Câu hỏi 4
- **Hiển thị trên slide:** Bảng ma trận hồi quy (toàn bộ đã có kết quả thật từ Người 5):
  1. **Tài khoản cũ (`NULL` + nâng cấp DB 7 cột cũ):** giữ `NULL` trên DB, đọc thành `in_app`, gửi 1 tin in-app, 0 email → **Đạt**.
  2. **Chọn rõ `in_app`:** 1 tin cho An, Chi không thấy, email = 0 → **Đạt**.
  3. **Chọn `email` + tải lại:** lưu bền vững `email`, gửi đúng 1 thư thử đúng địa chỉ/tiêu đề/nội dung, in-app = 0 → **Đạt**.
  4. **Phân công thất bại (Bình `BUSY` 409 tham số hóa cả `in_app` & `email`):** 0 tin, 0 email, DB giữ nguyên → **Đạt**.
  5. **Bổ sung nâng cao:** Khóa kênh trong giao dịch (đổi kênh trước khi callback chạy), chống trùng `event_key` 2 kênh, chứng minh OCP kênh thứ 3 `sms`, 2 KTV liên tiếp (`Chi=email`, `An=in_app`), và **10 cặp đồng thời thật** → **Đạt**.
- **Lời thoại (1.5 phút):** Đặt **Câu hỏi thảo luận 4:** *"Với chỉ 2 kênh gửi tin, lợi ích bảo trì nào đủ để nhóm chấp nhận thêm lớp Strategy và Factory?"* Chuyển tiếp sang phần Show Demo & Kết luận của Người 5.

---

## NGƯỜI 5 — Phần 7 & 8: Show Bằng Chứng Demo & Kết Luận (15 phút • Slide 14–16)

> **Nguyên tắc "Trình bày trước — Demo chỉ là Show ra thôi":** Người 5 không phải viết code hay sửa lỗi trực tiếp trên lớp. Toàn bộ 5 chặng demo đã chạy trước và chốt sạch; khi trình chiếu chỉ mở đúng cửa sổ/slide/terminal hiển thị kết quả thật (có sẵn slide dự phòng ngoại tuyến ngay trong `SLIDE_SEMINAR_A101.html`).

### Slide 14 — Phần 7: Kịch bản Show Demo 5 chặng (10 phút — mỗi chặng ~2 phút)

| Chặng Show | Thứ cần chiếu trên màn hình | Điểm cần chỉ nhanh cho lớp thấy |
| --- | --- | --- |
| **Chặng 1 — Hiện trạng A101** *(1.5 phút)* | Mở nhanh `http://127.0.0.1:8000` (hoặc chụp sẵn từ `docs/06-review.md`): danh sách phiếu A101 (`unassigned`), KTV `An (AVAILABLE)` và `Bình (BUSY)`. | Khớp 100% bối cảnh Người 1 nêu: Bình bị từ chối `409 TECH_UNAVAILABLE`, An nhận phiếu `200`, tải lại vẫn giữ nguyên. |
| **Chặng 2 — Bộ test AI & Độ phủ nhánh** *(2 phút)* | Chiếu kết quả lệnh đã chuẩn bị:<br>`pytest tests/test_job_service.py -v --cov=src.service --cov-branch --cov-report=term-missing` | Chỉ rõ `6 passed`, `job_service.py`: `52%` (`44 Stmts, 18 Miss, 12 Branch, 1 BrPart`), dòng `AssignJobService` phủ 100%, chừa `JobManagementService` cho phần tự viết; chỉ rõ assertion khóa thứ tự `repo → schedule_task` trong `tests/test_job_service.py`. |
| **Chặng 3 — Lỗi mô phỏng thiếu `COMMIT` vs. Mock** *(2.5 phút)* | Chiếu file `simulated_bug_no_commit.patch` + output chạy trên bản sao tạm (hoặc chạy 1 lệnh `repro_assign_persistence.py` nếu mở terminal):<br>- `tests/test_unit_service.py`: `3/3 PASSED`<br>- `tests/test_job_service.py`: `6/6 PASSED`<br>- `tests/test_assign_persistence_integration.py`: **`FAILED`** (`API='assigned'` vs `SQLite='unassigned'`). | Đây là khoảnh khắc trả lời thẳng câu hỏi đầu buổi: **9/9 unit test mock xanh hoàn toàn nhưng SQLite vẫn `unassigned`**! Sau `git apply -R` → đạt lại 100%. |
| **Chặng 4 — Kiến trúc Strategy/Factory (không sửa Service)** *(2 phút)* | Mở nhanh 3 tệp cạnh nhau: `src/service/job_service.py` (dòng 36–66), `src/notification/factory.py`, `src/notification/strategy.py` và `src/main.py` (dòng 36–49). | Cho lớp thấy tận mắt: `AssignJobService.assign()` **không có một câu `if` chọn kênh nào**; `create_app()` đăng ký `in_app` & `email` vào `NotificationStrategyFactory`. |
| **Chặng 5 — Kết quả hồi quy cuối cùng (`46/46`)** *(2 phút)* | Chiếu output cuối cùng:<br>- `pytest tests -v` → **`46 passed, 0 failed`** (`31.08s`)<br>- `pytest tests --ignore=tests/test_nfr_verification.py --cov=src --cov-branch` → **`91%` branch+line coverage** (`factory.py` & các router `100%`, `job_service.py` `95%`)<br>- `ruff check src tests scripts` → **`All checks passed!`** | Nhấn mạnh có đủ: migration DB cũ `NULL`, 2 KTV liên tiếp (`Chi=email`, `An=in_app`), đổi kênh sau khi lên lịch, chặn `403`/`400`, OCP kênh thứ 3 `sms`, và **10/10 cặp đồng thời thật**. |

### Slide 15 — Phần 8: Kết luận từ bằng chứng & Giới hạn trung thực (3 phút)
- **Trả lời câu hỏi đầu buổi:**
  1. Unit test dùng mock **bỏ lọt lỗi lưu dữ liệu** (thiếu `COMMIT` hoặc thiếu cột `UPDATE`) vì không thực thi SQL thật.
  2. **Bằng chứng xác minh dữ liệu bền vững** bắt buộc phải đến từ Integration Test đọc lại từ **kết nối SQLite mới** (`tests/test_assign_persistence_integration.py`, `scripts/repro_assign_persistence.py`) + tách biệt "đã lên lịch" khỏi "đã ghi hộp thư".
  3. **Quyết định thiết kế cần con người đánh giá:** Giữ ranh giới `NotificationDispatcher` + `NotificationStrategyFactory` ngoài Service để bảo toàn OCP/DIP, và khóa `notification_channel` ngay trong giao dịch phân công.
- **Công bố giới hạn trung thực:**
  - Lỗi thiếu `COMMIT` là **lỗi mô phỏng** trên bản sao riêng (`simulated_bug_no_commit.patch`); repo gốc Tutorial 6 đã lưu đúng.
  - Kênh `email` dùng hộp thư thử nghiệm cục bộ `email_outbox` (không dùng SMTP thật); `BackgroundTasks` chưa có outbox worker phục hồi khi crash sau commit.
  - Thẻ UI chọn kênh mới (`index.html`/`app.js`) đã tích hợp cùng nguồn và kiểm chứng toàn bộ qua API/SQLite thật; phần đo `NFR-01` chạy riêng không kèm `--cov` để tránh overhead tracing.

### Slide 16 — Thảo luận mở cùng lớp (2 phút)
- **Câu hỏi chốt buổi của Người 5:** *"Nếu chỉ được bổ sung **một ca kiểm thử duy nhất** trước khi triển khai hệ thống phân công A101 lên sản phẩm thật, bạn sẽ chọn ca nào và vì sao?"*
- **Gợi ý dẫn dắt 3 hướng trả lời hay của lớp:**
  1. Ca đọc lại SQLite bằng kết nối mới sau `POST /assign` (chống lỗi lưu giả / thiếu `COMMIT`).
  2. Ca tranh chấp đồng thời 2 điều phối viên giao cùng 1 phiếu (chống giao trùng trước giờ học).
  3. Ca đổi kênh thông báo ngay giữa lúc phân công & lúc chạy nền / nâng cấp DB cũ `NULL` (chống vỡ dữ liệu khi rollout tính năng mới).
