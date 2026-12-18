# 04 — Chẩn Đoán, Sửa Tối Thiểu & Phân Tích Mock vs. SQL (`fix-report.md`)

> **Vai thực hiện:** Kỹ sư bảo trì `[Mô phỏng]`.  
> **Trạng thái phân loại (Mục 11):** **`Lỗi mô phỏng`** — Phiên bản gốc (`09ec1fa`) **đã lưu đúng** (`RUN/03-persistence/persistence-check.md`). Toàn bộ quá trình tạo lỗi, bắt lỗi và sửa tối thiểu dưới đây chỉ thực hiện trên **bản sao tạm độc lập** (`scratch/a101-sim-bug`), tuyệt đối **không đưa thay đổi mô phỏng vào repo gốc**.

---

## 1. Thiết lập Lỗi mô phỏng (Mục 11)

Trên bản sao tạm độc lập, bỏ riêng việc cập nhật cột `status` trong câu lệnh `UPDATE repair_jobs` tại `src/repository/job_repository.py` (`assign_job_atomic`), nhưng vẫn giữ `RepairJob(..., status=JobStatus.ASSIGNED, ...)` ở giá trị trả về của hàm:
- API `POST /jobs/{job_id}/assign` vẫn trả HTTP `200` với JSON `{"status": "assigned", "assignee_email": ...}`.
- Trong SQLite thực tế, cột `assignee_id` và `assignee_email` đã được ghi, **nhưng cột `status` vẫn giữ nguyên `'unassigned'`**!
- Xem chênh lệch mã chi tiết tại [`simulated-bug.diff`](simulated-bug.diff).

---

## 2. Kết quả chạy TRƯỚC KHI SỬA trên bản sao chứa Lỗi mô phỏng

**Lệnh:**
```shell
D:\Tuto6_7\a101-helpdesk\.venv\Scripts\python.exe -m pytest tests/test_job_service.py tests/test_persistence_integration.py -vv
```

**Kết quả quan sát (TRƯỚC SỬA — Lỗi mô phỏng):**
- **`tests/test_job_service.py` (Unit test dùng `MagicMock(spec=JobRepository)`):** **`6/6 PASSED`** — **KHÔNG phát hiện được lỗi!**
- **`tests/test_persistence_integration.py` (Test tích hợp đọc SQLite qua kết nối `sqlite3` mới):** **`1/1 FAILED`** — **Bắt trúng lỗi!**

```text
tests/test_job_service.py::test_coordinator_assigns_new_job_to_available_an_schedules_single_notification PASSED [ 14%]
tests/test_job_service.py::test_technician_cannot_assign_job_raises_forbidden_without_repo_or_notification PASSED [ 28%]
tests/test_job_service.py::test_assign_missing_job_raises_job_not_found_without_notification PASSED [ 42%]
tests/test_job_service.py::test_assign_non_technician_email_raises_assignee_not_technician PASSED [ 57%]
tests/test_job_service.py::test_assign_to_busy_binh_raises_tech_unavailable_without_notification PASSED [ 71%]
tests/test_job_service.py::test_assign_already_assigned_or_concurrent_conflict_raises_job_already_assigned PASSED [ 85%]
tests/test_persistence_integration.py::test_assign_persists_status_and_assignee_in_fresh_sqlite_connection FAILED [100%]

E       AssertionError: Lệch dữ liệu DB! API trả status='assigned' nhưng SQLite vẫn giữ status='unassigned'
E       assert 'unassigned' == 'assigned'
=================== 1 failed, 6 passed, 1 warning in 2.16s ====================
```

---

## 3. Sửa tối thiểu trên bản sao và kết quả chạy SAU KHI SỬA

Khôi phục duy nhất mệnh đề `"SET status = :new_status, "` và tham số `"new_status": JobStatus.ASSIGNED.value` trong `assign_job_atomic` trên bản sao tạm (giữ nguyên ca test `test_persistence_integration.py`), sau đó chạy lại chính ca vừa phát hiện lỗi cùng toàn bộ bộ test đơn vị và hợp đồng cũ:

**Lệnh:**
```shell
D:\Tuto6_7\a101-helpdesk\.venv\Scripts\python.exe -m pytest tests/test_persistence_integration.py tests/test_job_service.py tests/test_job_router.py tests/test_unit_service.py tests/test_assign_job_contract.py -v
```

**Kết quả quan sát (SAU SỬA trên bản sao):**
```text
collected 30 items

tests\test_persistence_integration.py .                                  [  3%]
tests\test_job_service.py ......                                         [ 23%]
tests\test_job_router.py ........                                        [ 50%]
tests\test_unit_service.py ...                                           [ 60%]
tests\test_assign_job_contract.py ............                           [100%]

======================= 30 passed, 1 warning in 16.04s ========================
```

*(Sau khi thu thập đủ bằng chứng, bản sao tạm đã được dọn dẹp và mọi công việc mở rộng tiếp theo quay về repo gốc `D:\Tuto6_7\a101-helpdesk`.)*

---

## 4. Vì sao Unit Test dùng Mock KHÔNG phát hiện được sai lệch trong SQL? (Mục 12)

1. **Mock thay thế hoàn toàn lớp thực thi SQL:** Trong `tests/test_job_service.py`, `mock_job_repo = MagicMock(spec=JobRepository)` chỉ kiểm tra **hợp đồng lời gọi** (`assign_job_atomic(job_id=..., assignee_email=...)` được gọi đúng tham số) và trả về đối tượng `RepairJob(status=JobStatus.ASSIGNED, ...)` do chính test dựng sẵn trong bộ nhớ. Câu lệnh `UPDATE repair_jobs SET ...` của `SQLAlchemyJobRepository` **chưa bao giờ được thực thi**.
2. **Giá trị trả về trong bộ nhớ có thể nói dối về trạng thái đĩa:** Ngay cả trong lớp `SQLAlchemyJobRepository`, lập trình viên tạo đối tượng `RepairJob(..., status=JobStatus.ASSIGNED, ...)` trực tiếp từ bộ nhớ sau `UPDATE` thay vì đọc lại dòng vừa ghi. Do đó, phản hồi HTTP `200` cũng phản ánh đối tượng trong bộ nhớ (`"status": "assigned"`), che giấu hoàn toàn việc cột `status` trên SQLite chưa hề đổi!
3. **Bộ nhớ đệm ORM (Identity Map) cũng có thể đánh lừa test:** Nếu test tích hợp dùng lại chính phiên ORM hoặc đối tượng cũ trong bộ nhớ thay vì mở một kết nối mới (`sqlite3.connect()` / engine mới), test vẫn có thể đọc phải giá trị đã thay đổi trên bộ nhớ dù chưa `COMMIT` hoặc câu `UPDATE` bị thiếu cột.
4. **Kết luận kỹ nghệ kiểm thử:** Unit test dùng mock rất mạnh để xác minh **luật nghiệp vụ, phân quyền, thứ tự gọi và chống thông báo ma** với tốc độ mili-giây; nhưng **bắt buộc phải kết hợp Integration Test chạy trên DB thật và đọc lại từ kết nối mới** để xác minh câu lệnh SQL, giao dịch `COMMIT`, ràng buộc khóa và tính bền vững dữ liệu.
