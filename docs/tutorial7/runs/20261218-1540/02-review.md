# 02 — Đánh Giá Chất Lượng Kiểm Thử & Đo Độ Bao Phủ (`02-review.md`)

> **Vai thực hiện:** Người đánh giá test (độc lập với QA tự động hóa; nhận định mô phỏng đánh dấu `[Mô phỏng]`).  
> **Đối tượng đánh giá:** Bản đầu tiên của `tests/test_job_service.py` (lưu nguyên trạng tại `RUN/01-first/test_job_service.py.txt`) và `tests/test_job_router.py` (`RUN/01-first/test_job_router.py.txt`).

---

## 1. Đánh giá từng ca theo 4 tiêu chí chất lượng `[Mô phỏng]`

| Tiêu chí | Đánh giá bản đầu (`01-first`) | Phản ví dụ lỗi có thể lọt | Lý do & Cách cải thiện đã áp dụng |
| --- | --- | --- | --- |
| **1. Độ chặt của assertion** | **Trung bình** — Kiểm tra đúng `status`, `assignee_email`, mã lỗi `code`, nhưng chưa khóa chặt toàn bộ đối tượng trả về, `status_code` của `DomainError`, tham số truyền xuống `job_repo` ở các nhánh lỗi, và `actor`/`assignee_email` truyền từ Router xuống Service. | 1) `AssignJobService.assign` trả `RepairJob` thiếu `assignee_id` hoặc đổi `room`/`title` vẫn qua test.<br>2) Service gọi `job_repo.assign_job_atomic` sai `job_id` ở nhánh lỗi vẫn qua vì chỉ gán `side_effect`.<br>3) Router không chuẩn hóa email chữ hoa về chữ thường trước khi gọi Service nhưng mock vẫn trả thành công. | Bổ sung `assert result == assigned_job` & `result.assignee_id`, kiểm tra `exc_info.value.status_code`, kiểm tra `mock_job_repo.assign_job_atomic.assert_called_once_with(...)` ở mọi nhánh lỗi; tại Router kiểm tra `call_args.kwargs["actor"]`, `job_id`, `assignee_email == "an@example.test"` và kiểm tra `message` khác rỗng. |
| **2. Ca biên & ngoại lệ** | **Thiếu** — Chỉ phủ các nhánh chính của `AssignJobService.assign`, chưa phủ `JobManagementService` trong cùng mô-đun `job_service.py`, chưa phủ JSON hỏng, `assignee_id=None`, token hợp lệ nhưng lệch DB, ngoại lệ hạ tầng bất ngờ. | `JobManagementService.create_job` nhận chuỗi toàn khoảng trắng nếu bị gọi trực tiếp (bỏ qua Pydantic) ở dòng `88` không có unit test nào bảo vệ; hoặc JSON hỏng `{broken` gây `422`/`500` thay vì `400`. | Tách rõ yêu cầu chưa rõ khỏi ca biên AI bỏ sót (xem mục 2) và **để riêng danh sách cho sinh viên tự viết** (không viết thay theo mục 8 & 9). |
| **3. Kiểm tra thông báo** | **Cần siết chặt** — Bản đầu chỉ kiểm `mock_scheduler.assert_called_once_with(...)`, **không** kiểm thứ tự `repo.assign_job_atomic` phải xảy ra *trước* `schedule_task` và **không** kiểm `dispatcher.dispatch_assignment` chưa bị gọi đồng bộ trước khi tác vụ nền chạy. | Lập trình viên đặt `schedule_task(...)` *trước* `assign_job_atomic(...)` (hoặc gọi trực tiếp `dispatch_assignment(...)` đồng bộ trong `assign`) — khi DB lỗi ở sản phẩm thật sẽ phát sinh thông báo ma nhưng test bản đầu vẫn đạt! | Ghi nhận `call_order = ["repo.assign_job_atomic", "schedule_task"]`, khẳng định `mock_dispatcher.dispatch_assignment.assert_not_called()` ngay sau `assign()`, sau đó mới thực thi `scheduled_fn(*scheduled_args)` để chứng minh đúng 1 lần gọi với đúng đối số. |
| **4. Tính độc lập khi đổi thứ tự chạy** | **Đạt** — Mọi test dùng fixture function-scoped (`mock_job_repo`, `mock_dispatcher`, `mock_scheduler`, `router_client` với `tmp_path` riêng), không dùng biến toàn cục có thể thay đổi. | Nếu test dùng chung một instance `MagicMock` hoặc DB module-scoped, chạy đảo ngược thứ tự sẽ bị rò `call_count` hoặc đụng `JOB_ALREADY_ASSIGNED`. | Giữ thiết kế fixture cô lập; đã chạy thử tập con theo thứ tự đảo ngược và đạt 100%. |

---

## 2. Phân biệt Yêu cầu chưa rõ với Ca biên AI đã bỏ sót

### 2.1. Yêu cầu chưa rõ / lệch đặc tả (cần BA & nhóm chốt)
1. **Chênh lệch thông điệp `400 INVALID_REQUEST` (`D-01`):** `spec_assign_job.md` §5 ghi `"Dữ liệu yêu cầu phân công không hợp lệ."`, còn `src/main.py:93` trả `"Dữ liệu yêu cầu không hợp lệ."`.
2. **Thứ tự ưu tiên khi đồng thời có nhiều lỗi (`D-02`):** Ví dụ phiếu đã giao (`JOB_ALREADY_ASSIGNED`) và đồng thời chọn kỹ thuật viên đang `BUSY` (`TECH_UNAVAILABLE`) hoặc email không phải kỹ thuật viên — `spec_assign_job.md` §3 và `job_repository.py` trả `JOB_ALREADY_ASSIGNED` trước, còn `docs/diagrams/assign.mmd` vẽ ngược lại. Tương tự, khi vừa thiếu JWT (`401`) vừa sai `job_id` UUID (`400`), thứ tự ưu tiên chưa được đặc tả tường minh.
3. **Giả định `A-04`:** Một kỹ thuật viên `AVAILABLE` có được phép nhận nhiều phiếu liên tiếp mà không tự đổi sang `BUSY` hay không?
4. **Nhánh `if updated_job.assignee_id is not None and updated_job.assignee_email is not None:` (`src/service/job_service.py:54`):** Nếu Repository trả đối tượng thiếu `assignee_id`/`assignee_email`, hệ thống nên im lặng bỏ qua thông báo hay ném lỗi toàn vẹn?

### 2.2. Danh sách ca biên bị bỏ sót — Dành riêng cho sinh viên tự viết (không tự viết thay)

> Theo mục 8 và mục 9 của hướng dẫn Tutorial 7, Agent **không tự viết thay** các ca dưới đây để sinh viên trực tiếp thực hành viết test và nâng độ bao phủ `job_service.py` từ `62%` lên `>= 90%`:

1. **`JobManagementService.create_job` — thành công (`job_service.py:69, 81-103`):** Điều phối viên tạo phiếu với `room/title/description` có khoảng trắng hai đầu → xác nhận chuỗi được `.strip()`, sinh `UUIDv4`, `status == JobStatus.UNASSIGNED`, `assignee_id is None`.
2. **`JobManagementService.create_job` — từ chối kỹ thuật viên (`job_service.py:81-82`):** Kỹ thuật viên gọi `create_job` → ném `ForbiddenError`, `job_repo.create_job` không được gọi.
3. **`JobManagementService.create_job` — đầu vào toàn khoảng trắng (`job_service.py:84-88`):** Điều phối viên gọi trực tiếp với `room="   "` hoặc `title=""` → ném `InvalidInputError` (`400 INVALID_REQUEST`), không gọi `job_repo.create_job` (đây cũng là dòng `88` bị bỏ trống ngay cả ở bộ test Tutorial 6).
4. **`JobManagementService.list_jobs` (`job_service.py:114`):** Kiểm tra truyền đúng `actor`, `status`, `priority`, `query` xuống `job_repo.list_jobs`.
5. **`JobManagementService.list_technicians` (`job_service.py:123-125`):** Điều phối viên gọi → trả danh sách KTV; kỹ thuật viên gọi → ném `ForbiddenError`.
6. **Nhánh phòng thủ `AssignJobService.assign` khi `assignee_id is None` (`job_service.py:54` false branch):** Khi mock repo trả `RepairJob` có `assignee_id=None`, xác nhận `schedule_task` không bị gọi.
7. **Ngoại lệ hạ tầng bất ngờ trong `AssignJobService.assign`:** Khi `job_repo.assign_job_atomic` ném `RuntimeError("DB locked")`, xác nhận ngoại lệ không bị nuốt và `schedule_task` không bị gọi.
8. **Ca biên Router (`test_job_router.py`):**
   - Body JSON lỗi cú pháp (`content="{bad json"`, header `application/json`) → trả `400 INVALID_REQUEST` (không `422`/`500`).
   - `assignee_email: null` hoặc kiểu số `12345` → trả `400 INVALID_REQUEST`.
   - JWT hợp lệ chữ ký nhưng `sub` không tồn tại trong DB hoặc khác `role` với DB (`dependencies.py:62-63`) → trả `401 UNAUTHORIZED`.
   - Kỹ thuật viên đã đăng nhập gọi `POST /jobs/{job_id}/assign` với `assignee_email` của người khác (`chi@example.test`) → vẫn bị chặn `403 FORBIDDEN`.

---

## 3. So sánh đo độ bao phủ TRƯỚC và SAU trên cùng phạm vi

**Lệnh đo giữ nguyên giữa 2 lần:**
```shell
.\.venv\Scripts\python.exe -m pytest tests/test_job_service.py -v --cov=src.service --cov-report=term-missing
```

| Lần đo | Số ca đạt | Tổng câu lệnh (`job_service.py`) | Chưa chạy (`Miss`) | Dòng thiếu (`Missing`) | Tỷ lệ bao phủ (`Cover`) |
| --- | --- | --- | --- | --- | --- |
| **Lần 1 (Trước cải tiến — `01-first`)** | `6 passed` (0.82s) | `40` | `15` | `69, 81-103, 114, 123-125` | **`62%`** |
| **Lần 2 (Sau cải tiến assertion ở các ca đã có)** | `6 passed` (0.66s) | `40` | `15` | `69, 81-103, 114, 123-125` | **`62%`** |

### Giải thích khoảng trống (`62% < 90%`)
- Toàn bộ lớp `AssignJobService` (dòng `25-62`) đã đạt **100% câu lệnh** ngay từ lần 1.
- 15 câu lệnh chưa chạy (`69, 81-103, 114, 123-125`) nằm trọn trong lớp **`JobManagementService`** (`__init__`, `create_job`, `list_jobs`, `list_technicians`) đặt chung tệp `src/service/job_service.py`.
- Ở lần 2, Agent chỉ siết chặt assertion trên 6 ca hiện có (kiểm thứ tự gọi `repo -> schedule_task`, kiểm không gọi đồng bộ `dispatch_assignment`, kiểm `status_code` và tham số truyền xuống repo) và **cố ý không viết thay** 5 nhóm ca cho `JobManagementService` (đã liệt kê ở mục 2.2) để sinh viên tự bổ sung và quan sát độ phủ tăng từ `62%` lên `100%`.
- **Bài học cốt lõi:** Độ bao phủ câu lệnh giữ nguyên `62%` ở cả hai lần đo, nhưng khả năng phát hiện lỗi thực tế ở lần 2 cao hơn hẳn (bắt được lỗi lên lịch thông báo trước khi ghi DB và lỗi gọi đồng bộ `dispatch_assignment`). Statement coverage cao là điều kiện cần, không phải điều kiện đủ để test có chất lượng.

### Log chạy lần 2 (sau khi cải tiến assertion)
```text
============================= test session starts =============================
platform win32 -- Python 3.12.13, pytest-8.4.2, pluggy-1.7.0
rootdir: D:\Tuto6_7\a101-helpdesk
configfile: pyproject.toml
plugins: anyio-4.16.0, platformdirs-4.15.1, cov-6.3.0
collected 6 items

tests\test_job_service.py ......                                         [100%]

Name                         Stmts   Miss  Cover   Missing
----------------------------------------------------------
src\service\__init__.py          0      0   100%
src\service\job_service.py      40     15    62%   69, 81-103, 114, 123-125
----------------------------------------------------------
TOTAL                           40     15    62%
======================== 6 passed, 1 warning in 0.66s =========================
```
- Kiểm chứng bổ sung `tests/test_job_router.py`: `8 passed, 1 warning in 1.40s`.
- Kiểm chứng tính độc lập theo thứ tự đảo ngược trên `tests/test_job_service.py`: `4 passed` (xác nhận không phụ thuộc thứ tự chạy).
