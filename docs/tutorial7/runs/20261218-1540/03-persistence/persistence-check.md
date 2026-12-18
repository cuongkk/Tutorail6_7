# 03 — Kiểm Chứng Tính Bền Vững Dữ Liệu Trên Phiên Bản Gốc (`persistence-check.md`)

> **Vai thực hiện:** QA tích hợp `[Mô phỏng]`.  
> **Đối tượng kiểm thử:** Phiên bản gốc của `a101-helpdesk` (commit `09ec1fa`, chưa sửa mã ứng dụng).  
> **Tệp kiểm thử đã lưu vào bộ test chính:** `tests/test_persistence_integration.py`.

---

## 1. Quy trình kiểm tra độc lập (Mục 10)

1. Tạo database SQLite tạm độc lập (`tmp_path/persistence_independent.db`), khởi tạo đầy đủ bảng bằng `init_db()`.
2. Tạo một điều phối viên (`dieuphoi.tichhop@example.test`), một kỹ thuật viên sẵn sàng (`ktv.tichhop@example.test`, `availability='AVAILABLE'`) và một phiếu mới phòng `A101-INT` bằng `SQLAlchemyJobRepository.create_job()` thật.
3. Mở kết nối `sqlite3.connect()` thô độc lập (không qua ORM session/cache) để ghi nhận trạng thái ban đầu: `status='unassigned'`, `assignee_id=None`, `assignee_email=None`, bảng `notifications` cho phiếu này rỗng (`0` dòng).
4. Gắn bộ theo dõi riêng vào `notification_dispatcher.dispatch_assignment` để tách biệt bằng chứng **"đã lên lịch"** khỏi **"đã ghi vào hộp thư"**.
5. Gọi `POST /jobs/{job_id}/assign` với `{"assignee_email": "ktv.tichhop@example.test"}` bằng JWT điều phối viên (`TestClient` chờ `BackgroundTasks` hoàn tất trước khi trả response).
6. Mở **kết nối `sqlite3.connect()` hoàn toàn mới** đọc trực tiếp `repair_jobs` (`status`, `assignee_id`, `assignee_email`) và bảng `notifications`, đồng thời gọi `GET /notifications` bằng JWT của kỹ thuật viên nhận việc.

---

## 2. Kết quả chạy thực tế trên phiên bản gốc

- **Lệnh:** `.\.venv\Scripts\python.exe -m pytest tests/test_persistence_integration.py -vv`
- **Kết quả:** **`1 passed, 0 failed` trong `1.37s`** → **Phiên bản gốc LƯU ĐÚNG** (không có lỗi lưu `status` trong `SQLAlchemyJobRepository.assign_job_atomic`).

| Hạng mục đối chiếu | Ban đầu (SQLite mới) | Phản hồi API (`200 OK`) | Sau giao dịch (SQLite mới) | Kết luận |
| --- | --- | --- | --- | --- |
| `status` | `unassigned` | `assigned` | `assigned` | **Khớp** |
| `assignee_id` | `None` | *(không trả trong response)* | `<tech_id>` (UUID KTV) | **Khớp** |
| `assignee_email` | `None` | `ktv.tichhop@example.test` | `ktv.tichhop@example.test` | **Khớp** |
| Tác vụ nền — **Đã lên lịch** | `0` sự kiện | — | `1` sự kiện `(job_id, tech_id, ktv.tichhop@example.test)` | **Đạt** |
| Hộp thư — **Đã ghi vào SQLite & API** | `0` bản ghi | — | `1` bản ghi trong bảng `notifications` (`event_key = assign:<job_id>:ktv.tichhop@example.test`) + `1` mục qua `GET /notifications` | **Đạt** |

```text
tests/test_persistence_integration.py::test_assign_persists_status_and_assignee_in_fresh_sqlite_connection PASSED [100%]
======================== 1 passed, 1 warning in 1.37s =========================
```

## 3. Hành động tiếp theo theo Mục 11

Vì phiên bản gốc **đã lưu đúng**, theo bảng quyết định tại Mục 11 & 12:
- Giữ nguyên nguyên vẹn mã nguồn repo gốc.
- Tạo bản sao tạm độc lập ngoài repo gốc (trong thư mục `scratch`), chỉ bỏ riêng việc cập nhật cột `status` trong câu lệnh `UPDATE repair_jobs` của `assign_job_atomic` để tạo **Lỗi mô phỏng**.
- Chạy đồng thời unit test dùng mock (`tests/test_job_service.py`) và test tích hợp (`tests/test_persistence_integration.py`), sau đó sửa tối thiểu trên bản sao và lưu bằng chứng vào `RUN/04-fix/`.
