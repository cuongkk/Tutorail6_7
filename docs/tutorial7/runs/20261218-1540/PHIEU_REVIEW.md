# Phiếu Review Ngoại Tuyến — Tutorial 7 (A101 Helpdesk)

> **Hướng dẫn sử dụng:** Nhóm mở phiếu này cùng [`BAO_CAO.html`](BAO_CAO.html) (hoặc [`BAO_CAO.md`](BAO_CAO.md)) để tự rà soát, điền ô quyết định `[ ] Đạt / [ ] Cần sửa` và phân công sinh viên hoàn thiện các ca kiểm thử biên còn mở.

---

## 1. Bảng kiểm bằng chứng từng chặng (Nhóm tự đánh dấu quyết định)

| # | Hạng mục nghiệm thu | Bằng chứng cần mở đối chiếu | Trạng thái Agent báo cáo | Quyết định của nhóm | Ghi chú người review |
| --- | --- | --- | --- | --- | --- |
| 1 | Mốc ban đầu & bảo toàn công việc Tutorial 6 | [`00-baseline.md`](00-baseline.md), `diagrams-before/*.mmd` | Commit mốc `09ec1fa`, `18/18` test cũ đạt, `93%` coverage, `ruff` 0 lỗi; phát hiện 4 điểm lệch nhỏ `D-01..D-04`. | `[ ] Đạt`  `[ ] Cần sửa` | |
| 2 | Bộ kiểm thử AI sinh lần đầu (nguyên trạng) | [`01-first/test_plan.md`](01-first/test_plan.md), [`test_job_service.py.txt`](01-first/test_job_service.py.txt), [`test_job_router.py.txt`](01-first/test_job_router.py.txt), [`pytest-first-run.log`](01-first/pytest-first-run.log) | 6 ca Service (`MagicMock(spec=...)`) + 8 ca Router tách HTTP khỏi ngoại lệ nghiệp vụ; `14/14` đạt, `job_service.py` phủ `62%`. | `[ ] Đạt`  `[ ] Cần sửa` | |
| 3 | Đánh giá 4 tiêu chí, siết assertion & đo trước–sau | [`02-review.md`](02-review.md) | Siết thứ tự `repo -> schedule_task`, chống gọi đồng bộ `dispatch_assignment`, giữ nguyên `62%` (chủ động chừa phần `JobManagementService` cho sinh viên). | `[ ] Đạt`  `[ ] Cần sửa` | |
| 4 | Kiểm chứng bền vững DB trên phiên bản gốc | [`03-persistence/persistence-check.md`](03-persistence/persistence-check.md), `tests/test_persistence_integration.py` | Phiên bản gốc **lưu đúng** qua kết nối `sqlite3` thô mới; tách riêng bằng chứng "đã lên lịch" vs "đã ghi vào hộp thư". | `[ ] Đạt`  `[ ] Cần sửa` | |
| 5 | Tái hiện & sửa tối thiểu Lỗi mô phỏng trên bản sao độc lập | [`04-fix/fix-report.md`](04-fix/fix-report.md), [`04-fix/simulated-bug.diff`](04-fix/simulated-bug.diff) | **Lỗi mô phỏng** (chỉ trên bản sao tạm): 6/6 unit test mock vẫn đạt trong khi integration test bắt trúng `status='unassigned'`; sau sửa tối thiểu đạt `30/30`. Repo gốc sạch. | `[ ] Đạt`  `[ ] Cần sửa` | |
| 6 | Phân tích tác động & Thiết kế Strategy/Factory | [`05-impact.md`](05-impact.md), `diagrams-before/` vs `diagrams-after/` | Tách `NotificationStrategy` (`strategy.py`) & `get_notification_strategy` (`factory.py`) ngoài `AssignJobService`; chữ ký `assign` không đổi, 0 nhánh chọn kênh trong `assign`. | `[ ] Đạt`  `[ ] Cần sửa` | |
| 7 | Triển khai kênh `IN_APP`/`EMAIL` & Migration DB cũ | `src/db/database.py`, `src/notification/*`, `src/api/*`, `src/static/*` | `init_db()` tự nâng cấp schema cũ an toàn (`DEFAULT 'IN_APP'`); API hồ sơ chặn đổi kênh người khác (`403`) & kênh sai (`400`); không dùng SMTP thật. | `[ ] Đạt`  `[ ] Cần sửa` | |
| 8 | Hồi quy toàn bộ, 10 cặp đồng thời & giới hạn còn lại | [`06-regression/regression-report.md`](06-regression/regression-report.md) | Hồi quy đạt trên API/SQLite độc lập (10/10 cặp đồng thời hỗn hợp `EMAIL`/`IN_APP`, 2 KTV liên tiếp); ghi rõ phần UI chưa chạy trình duyệt trực tiếp trong phiên này. | `[ ] Đạt`  `[ ] Cần sửa` | |

---

## 2. Danh sách ca kiểm thử biên dành riêng cho sinh viên tự viết

> Agent **không tự viết thay** các ca sau (theo Mục 8 & 9). Nhóm phân công thành viên viết thêm vào `tests/test_job_service.py` và `tests/test_job_router.py`, sau đó chạy lại `pytest tests/test_job_service.py --cov=src.service --cov-report=term-missing` để nâng độ bao phủ `job_service.py` từ `62%` lên `>= 90%`:

- [ ] **SV-01 (`job_service.py:69, 81-103`):** `JobManagementService.create_job` với điều phối viên hợp lệ — kiểm tra `.strip()` khoảng trắng, `status == UNASSIGNED`, `assignee_id is None`, gọi `job_repo.create_job`.
- [ ] **SV-02 (`job_service.py:81-82`):** `JobManagementService.create_job` với kỹ thuật viên — ném `ForbiddenError` (`403`), không gọi repo.
- [ ] **SV-03 (`job_service.py:84-88`):** `JobManagementService.create_job` với `room="   "` hoặc `title=""` — ném `InvalidInputError` (`400`), phủ dòng `88`.
- [ ] **SV-04 (`job_service.py:114`):** `JobManagementService.list_jobs` — kiểm tra ủy quyền đúng `actor, status, priority, query`.
- [ ] **SV-05 (`job_service.py:123-125`):** `JobManagementService.list_technicians` — đạt với `coordinator`, ném `ForbiddenError` với `technician`.
- [ ] **SV-06 (`job_service.py:54` nhánh False):** `AssignJobService.assign` khi mock repo trả `RepairJob` có `assignee_id=None` — xác nhận không gọi `schedule_task`.
- [ ] **SV-07 (`AssignJobService.assign` ngoại lệ hạ tầng):** Mock repo ném `RuntimeError("DB locked")` — xác nhận không nuốt lỗi và không lên lịch thông báo.
- [ ] **SV-08 (`test_job_router.py` ca biên HTTP):** JSON hỏng cú pháp `{broken`, `assignee_email: null`, `assignee_email: 12345` → `400 INVALID_REQUEST` (không `422`/`500`); JWT đúng chữ ký nhưng `sub` không khớp DB → `401 UNAUTHORIZED`.

---

## 3. Câu hỏi thảo luận bắt buộc cho nhóm trước khi chốt nghiệm thu

### Câu hỏi 1: Vì sao bộ unit test dùng `MagicMock(spec=JobRepository)` vẫn đạt 100% (`6/6 PASSED`) khi xảy ra lỗi bỏ quên cập nhật cột `status` trong câu lệnh SQL?
- **Gợi ý đối chiếu:** Mở [`04-fix/fix-report.md`](04-fix/fix-report.md) §4 và [`04-fix/simulated-bug.diff`](04-fix/simulated-bug.diff).
- **Câu trả lời tóm tắt của nhóm:**
  - `................................................................................`
  - `................................................................................`

### Câu hỏi 2: Nếu nhà trường yêu cầu bổ sung kênh thông báo thứ ba là **`SMS`**, cần sửa hoặc thêm những thành phần nào trong mã nguồn A101? `AssignJobService.assign` có phải sửa dòng nào không? Vì sao?
- **Gợi ý đối chiếu:** Mở [`05-impact.md`](05-impact.md) §3–4, `src/notification/strategy.py`, `src/notification/factory.py`, và test `test_ocp_adding_third_channel_requires_zero_changes_to_assign_job_service` trong `tests/test_notification_channels.py`.
- **Câu trả lời tóm tắt của nhóm:**
  - Thành phần cần thêm/sửa: `.....................................................`
  - `AssignJobService.assign` có phải sửa không? `[ ] Có`  `[ ] Không` — Lý do: `........`

---

## 4. Quyết định chốt & Chữ ký rà soát của nhóm

- **Quyết định chung:** `[ ] Chấp nhận bàn giao Tutorial 7`   `[ ] Yêu cầu bổ sung trước khi nộp`
- **Các giả định cần xác nhận thêm (`D-01`, `A-04`, kiểm thử giao diện trình duyệt mục kênh `EMAIL`):**
  - `................................................................................`
- **Người rà soát / Ngày:** `___________________________ / ____-____-2026`
