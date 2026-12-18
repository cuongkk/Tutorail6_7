# 05 — Tài liệu Thiết kế & Phản biện Kiến trúc (`a101-helpdesk`)

> **Vai thực hiện:** Kiến trúc sư (Phần 1–3) → Phản biện thiết kế (Phần 4).  
> **Đầu vào:** `docs/02-requirements.md` (v1.1), `docs/04-backlog.md`, `features/assign_job.feature`.  
> **Trạng thái kiểm tra cú pháp Mermaid:** Máy chạy hiện tại không cài sẵn `mmdc` (`mermaid-cli`); toàn bộ 3 sơ đồ (`use-case.mmd`, `classes.mmd`, `assign.mmd`) đã được **rà soát bằng mắt** về cú pháp Mermaid (đặt nhãn có ký tự đặc biệt trong dấu ngoặc kép, không dùng thẻ HTML, tuân thủ chuẩn `flowchart`, `classDiagram`, `sequenceDiagram`).

---

## 1. Ba sơ đồ kiến trúc

### 1.1. Sơ đồ Ca sử dụng (`docs/diagrams/use-case.mmd`)

```mermaid
flowchart LR
    Coord(["Điều phối viên (Coordinator)"])
    Tech(["Kỹ thuật viên (Technician)"])
    NotifSvc[["Dịch vụ thông báo nội bộ (BackgroundTasks + SQLite)"]]

    subgraph System["Ranh giới hệ thống: a101-helpdesk (Phòng học A101)"]
        direction TB

        subgraph CurrentScope["Phạm vi hiện tại (MVP Demo A101)"]
            UC_LOGIN("UC-01: Đăng nhập & Xác thực JWT [FR-01, NFR-04]")
            UC_CREATE("UC-02: Tạo phiếu sự cố [FR-02, FR-05]")
            UC_LIST_ALL("UC-03: Xem & lọc toàn bộ phiếu [FR-03, NFR-01]")
            UC_ASSIGN("UC-04: Phân công phiếu cho KTV sẵn sàng [FR-04, FR-05, NFR-02]")
            UC_CHECK_AVAIL("UC-04a: Kiểm tra sẵn sàng & chống giao trùng tại thời điểm ghi [FR-04, NFR-02]")
            UC_SEND_NOTIF("UC-05: Ghi thông báo hộp thư nội bộ sau commit [FR-06, NFR-03]")
            UC_VIEW_MINE("UC-06: Xem phiếu được giao của mình [FR-03]")
            UC_VIEW_INBOX("UC-07: Xem hộp thư thông báo cá nhân [FR-06]")
            UC_RELOAD_409("UC-04b: Tải lại danh sách khi gặp xung đột 409 [FR-07]")
        end

        subgraph FutureScope["Phạm vi tương lai (Chưa triển khai bản đầu)"]
            UC_OFFLINE("UC-08: Xem danh sách đã đồng bộ khi ngoại tuyến [FR-08 - Tương lai]")
            UC_REPORT("UC-09: Xuất báo cáo sự cố cuối ngày [FR-09 - Tương lai]")
        end
    end

    Coord --> UC_LOGIN
    Coord --> UC_CREATE
    Coord --> UC_LIST_ALL
    Coord --> UC_ASSIGN
    Coord -.-> UC_REPORT

    Tech --> UC_LOGIN
    Tech --> UC_VIEW_MINE
    Tech --> UC_VIEW_INBOX
    Tech -.-> UC_OFFLINE

    UC_CREATE -. "<<include>> (bắt buộc)" .-> UC_LOGIN
    UC_LIST_ALL -. "<<include>> (bắt buộc)" .-> UC_LOGIN
    UC_ASSIGN -. "<<include>> (bắt buộc)" .-> UC_LOGIN
    UC_ASSIGN -. "<<include>> (bắt buộc)" .-> UC_CHECK_AVAIL
    UC_ASSIGN -. "<<include>> (sau commit)" .-> UC_SEND_NOTIF
    UC_RELOAD_409 -. "<<extend>> (tùy chọn khi HTTP 409)" .-> UC_ASSIGN
    UC_VIEW_MINE -. "<<include>> (bắt buộc)" .-> UC_LOGIN
    UC_VIEW_INBOX -. "<<include>> (bắt buộc)" .-> UC_LOGIN

    UC_SEND_NOTIF --> NotifSvc
    NotifSvc --> UC_VIEW_INBOX

    style FutureScope fill:#f5f5f5,stroke:#888,stroke-dasharray: 5 5
    style CurrentScope fill:#eef6ff,stroke:#2b6cb0
```

- **Giải thích `<<include>>` vs `<<extend>>`:**
  - `<<include>>` dùng cho hành vi **bắt buộc luôn xảy ra**: mọi thao tác nghiệp vụ bắt buộc qua xác thực JWT (`UC-01`); mọi thao tác phân công thành công bắt buộc kiểm tra điều kiện tại thời điểm ghi (`UC-04a`) và kích hoạt ghi thông báo sau commit (`UC-05`).
  - `<<extend>>` dùng cho hành vi **tùy chọn/điều kiện**: `UC-04b` chỉ kích hoạt trên giao diện khi máy chủ trả `409 Conflict` để tự động tải lại danh sách phiếu & kỹ thuật viên.
- **Đánh dấu phạm vi tương lai:** `UC-08` (xem ngoại tuyến, `FR-08`) và `UC-09` (báo cáo cuối ngày, `FR-09`) được tách vào khối nét đứt `FutureScope`.

---

### 1.2. Sơ đồ Lớp (`docs/diagrams/classes.mmd`)

```mermaid
classDiagram
    direction TB

    class UserRole {
        <<enumeration>>
        COORDINATOR
        TECHNICIAN
    }

    class TechnicianAvailability {
        <<enumeration>>
        AVAILABLE
        BUSY
    }

    class JobStatus {
        <<enumeration>>
        UNASSIGNED
        ASSIGNED
    }

    class JobPriority {
        <<enumeration>>
        LOW
        MEDIUM
        HIGH
        URGENT
    }

    class User {
        +str id
        +str email
        +str full_name
        +UserRole role
        +bool is_coordinator()
    }

    class Technician {
        +TechnicianAvailability availability
        +bool is_available()
    }

    class RepairJob {
        +UUID job_id
        +str room
        +str title
        +str description
        +JobPriority priority
        +JobStatus status
        +str|None assignee_id
        +str|None assignee_email
        +datetime created_at
        +datetime updated_at
        +bool is_unassigned()
    }

    class Notification {
        +str id
        +UUID job_id
        +str recipient_id
        +str recipient_email
        +str message
        +str event_key
        +datetime created_at
    }

    class JobRepository {
        <<abstract>>
        +create_job(job: RepairJob) RepairJob
        +list_jobs(actor: User, status: JobStatus|None, priority: JobPriority|None, query: str|None) list~RepairJob~
        +get_job_by_id(job_id: UUID) RepairJob|None
        +list_technicians() list~Technician~
        +assign_job_atomic(job_id: UUID, assignee_email: str) RepairJob
    }

    class SQLAlchemyJobRepository {
        -Callable session_factory
        +create_job(job: RepairJob) RepairJob
        +list_jobs(actor: User, status: JobStatus|None, priority: JobPriority|None, query: str|None) list~RepairJob~
        +get_job_by_id(job_id: UUID) RepairJob|None
        +list_technicians() list~Technician~
        +assign_job_atomic(job_id: UUID, assignee_email: str) RepairJob
    }

    class NotificationRepository {
        <<abstract>>
        +create_idempotent(notification: Notification) bool
        +list_for_recipient(recipient_id: str) list~Notification~
    }

    class SQLAlchemyNotificationRepository {
        -Callable session_factory
        +create_idempotent(notification: Notification) bool
        +list_for_recipient(recipient_id: str) list~Notification~
    }

    class NotificationDispatcher {
        <<interface>>
        +dispatch_assignment(job: RepairJob, recipient_id: str, recipient_email: str) None
    }

    class InAppNotificationDispatcher {
        -NotificationRepository notification_repo
        +dispatch_assignment(job: RepairJob, recipient_id: str, recipient_email: str) None
    }

    class AssignJobService {
        -JobRepository job_repo
        -NotificationDispatcher notification_dispatcher
        +assign(actor: User, job_id: UUID, assignee_email: str, schedule_task: Callable) RepairJob
    }

    User <|-- Technician : kế thừa
    User "1" --> "0..*" RepairJob : phụ trách (assignee_id)
    Technician "1" --> "0..*" Notification : nhận thông báo
    RepairJob "1" --> "0..1" Notification : phát sinh sự kiện giao

    JobRepository <|.. SQLAlchemyJobRepository : cài đặt
    NotificationRepository <|.. SQLAlchemyNotificationRepository : cài đặt
    NotificationDispatcher <|.. InAppNotificationDispatcher : cài đặt

    AssignJobService --> JobRepository : phụ thuộc trừu tượng
    AssignJobService --> NotificationDispatcher : phụ thuộc trừu tượng
    InAppNotificationDispatcher --> NotificationRepository : ghi hộp thư độc lập
```

- **Vì sao dùng Repository Pattern?**
  1. **Tách biệt nghiệp vụ khỏi cơ chế lưu trữ:** `AssignJobService` và các dataclass miền (`src/domain/repair_job.py`) không phụ thuộc vào SQLAlchemy ORM hay cú pháp SQLite.
  2. **Kiểm thử nhanh và độc lập:** Có thể tiêm `JobRepository` giả (in-memory fake) khi viết unit test cho `AssignJobService` mà không cần chạm DB thật, và tiêm `SQLAlchemyJobRepository` cho integration/concurrency test.
  3. **Dễ tiến hóa hạ tầng:** Nếu trường nâng cấp từ SQLite lên PostgreSQL khi mở rộng nhiều tòa nhà, chỉ cần thay lớp cài đặt Repository mà giữ nguyên hợp đồng `AssignJobService` và Router.

---

### 1.3. Sơ đồ Tuần tự luồng phân công (`docs/diagrams/assign.mmd`)

```mermaid
sequenceDiagram
    autonumber
    actor Browser as Trình duyệt (UI cùng nguồn)
    participant API as API Router & JWT Auth (job_router.py)
    participant Service as AssignJobService (job_service.py)
    participant Repo as SQLAlchemyJobRepository (job_repository.py)
    participant DB as SQLite (WAL + BEGIN IMMEDIATE)
    participant BG as BackgroundTasks (InAppNotificationDispatcher)

    Browser->>API: POST /jobs/{job_id}/assign (Authorization: Bearer JWT, {assignee_email})
    API->>API: Xác thực định dạng job_id (UUID) & body
    alt Đầu vào sai định dạng (thiếu/sai email hoặc job_id không phải UUID)
        API-->>Browser: 400 Bad Request {"code": "INVALID_REQUEST" / "INVALID_JOB_ID", ...}
    end

    API->>API: Xác minh chữ ký JWT & tải danh tính User
    alt Thiếu hoặc sai/hết hạn JWT
        API-->>Browser: 401 Unauthorized {"code": "UNAUTHORIZED", ...}
    end

    API->>Service: assign(actor, job_id, assignee_email, background_tasks.add_task)
    Service->>Service: Kiểm tra actor.role == COORDINATOR
    alt actor không phải Điều phối viên (VD: Kỹ thuật viên tự giao)
        Service-->>API: Raise ForbiddenError
        API-->>Browser: 403 Forbidden {"code": "FORBIDDEN", ...}
    end

    Service->>Repo: assign_job_atomic(job_id, assignee_email)
    Repo->>DB: BEGIN IMMEDIATE (khóa ghi nguyên tử)
    Repo->>DB: SELECT job WHERE id = :job_id
    alt Không tồn tại phiếu
        Repo->>DB: ROLLBACK
        Repo-->>Service: Raise JobNotFoundError
        Service-->>API: Raise JobNotFoundError
        API-->>Browser: 404 Not Found {"code": "JOB_NOT_FOUND", ...}
    end

    Repo->>DB: SELECT technician WHERE email = :assignee_email AND role = 'technician'
    alt Email không thuộc kỹ thuật viên
        Repo->>DB: ROLLBACK
        Repo-->>Service: Raise AssigneeNotTechnicianError
        API-->>Browser: 409 Conflict {"code": "ASSIGNEE_NOT_TECHNICIAN", ...}
    end

    alt Kỹ thuật viên đang BUSY (availability != 'AVAILABLE')
        Repo->>DB: ROLLBACK
        Repo-->>Service: Raise TechnicianUnavailableError
        API-->>Browser: 409 Conflict {"code": "TECH_UNAVAILABLE", "message": "Kỹ thuật viên đang bận"}
    end

    Repo->>DB: UPDATE repair_jobs SET status='assigned', assignee_id=:tech_id, assignee_email=:email WHERE id=:job_id AND status='unassigned' AND assignee_id IS NULL
    alt rowcount == 0 (phiếu đã được giao trước đó hoặc bị tranh chấp đồng thời)
        Repo->>DB: ROLLBACK
        Repo-->>Service: Raise JobAlreadyAssignedError
        API-->>Browser: 409 Conflict {"code": "JOB_ALREADY_ASSIGNED", ...}
    end

    Repo->>DB: COMMIT (chốt trạng thái & người nhận nguyên tử)
    Repo-->>Service: Trả về RepairJob đã cập nhật

    Note over Service,BG: Chỉ lên lịch thông báo SAU KHI DB COMMIT thành công
    Service->>BG: schedule_task(dispatcher.dispatch_assignment, job, tech_id, email)
    Service-->>API: Trả về RepairJob
    API-->>Browser: 200 OK {"job_id": ..., "assignee_email": ..., "status": "assigned"}

    par Chạy nền sau phản hồi HTTP 200
        BG->>DB: Mở phiên kết nối riêng -> INSERT OR IGNORE notification (UNIQUE event_key)
        DB-->>BG: COMMIT hộp thư của kỹ thuật viên được giao
    end
```

---

## 2. Quyết định thiết kế cốt lõi

1. **Phân tách 4 lớp rõ ràng (Router → Service → Repository → Database):**
   - **API Router (`src/api/job_router.py`):** Chịu trách nhiệm trích xuất và xác minh JWT qua dependency injection (`get_current_user`), kiểm tra định dạng HTTP/JSON/UUID (chuyển lỗi validation của FastAPI thành `400` thay vì `422` để khớp hợp đồng), ánh xạ ngoại lệ miền sang mã HTTP (`400`/`401`/`403`/`404`/`409`).
   - **Service (`src/service/job_service.py`):** `AssignJobService.assign` kiểm tra quyền vai trò (`actor.is_coordinator()`), điều phối gọi Repository, và chỉ lên lịch thông báo sau khi Repository commit thành công. Tránh dồn toàn bộ nghiệp vụ vào một lớp `Coordinator` hay "God Manager".
   - **Repository (`src/repository/job_repository.py`):** Đóng gói truy vấn và cập nhật có điều kiện trong một giao dịch SQLite duy nhất.
   - **Domain (`src/domain/repair_job.py`):** Chứa các dataclass bất biến/thuần túy (`User`, `Technician`, `RepairJob`, `Notification`), enum trạng thái và hệ thống ngoại lệ miền có mã lỗi cấu trúc.
2. **Chống giao trùng nguyên tử (Atomic Conditional Update + `BEGIN IMMEDIATE`):**
   - SQLite được bật chế độ `PRAGMA journal_mode=WAL`, `PRAGMA foreign_keys=ON`, và `PRAGMA busy_timeout=5000` (5 giây).
   - Khi phân công, `assign_job_atomic` mở giao dịch `BEGIN IMMEDIATE` để xếp hàng các luồng ghi đồng thời mà không gây deadlock `SQLITE_BUSY`, kiểm tra tồn tại phiếu (`404`), kiểm tra kỹ thuật viên tồn tại (`409 ASSIGNEE_NOT_TECHNICIAN`) và `availability == 'AVAILABLE'` (`409 TECH_UNAVAILABLE`), sau đó chạy câu lệnh `UPDATE repair_jobs SET status = 'assigned', assignee_id = ?, assignee_email = ?, updated_at = ? WHERE id = ? AND status = 'unassigned' AND assignee_id IS NULL`.
   - Nếu `rowcount == 0`, giao dịch rollback và ném `JobAlreadyAssignedError` (`409 JOB_ALREADY_ASSIGNED`). Không có bất kỳ thông báo nào được lên lịch.
3. **Thông báo nền với `FastAPI BackgroundTasks` và giới hạn tin cậy:**
   - Chỉ gọi `background_tasks.add_task(...)` **sau khi** `assign_job_atomic` đã `COMMIT` thành công.
   - Tác vụ nền gọi `InAppNotificationDispatcher`, mở phiên kết nối SQLite riêng thông qua `SQLAlchemyNotificationRepository`, và chống ghi trùng bằng ràng buộc `UNIQUE(event_key)` với `event_key = f"assign:{job.job_id}:{recipient_email}"` (bắt `IntegrityError` để đảm bảo idempotent).
   - **Giới hạn đã biết:** `BackgroundTasks` chạy trong cùng tiến trình ứng dụng sau khi gửi phản hồi HTTP `200`. Nếu tiến trình bị dừng đột ngột (crash/`SIGKILL`) ngay giữa thời điểm `COMMIT` giao dịch phiếu và thời điểm tác vụ nền ghi vào bảng `notifications`, thông báo có thể bị mất. Hệ thống bản đầu **không** khẳng định có bảo đảm giao tin (at-least-once delivery) do chưa có bảng Transactional Outbox và worker phục hồi.
4. **Không dùng trạng thái toàn cục có thể thay đổi (No Mutable Global State):**
   - Toàn bộ cấu hình (`AppConfig`), `Engine`, `session_factory`, `JobRepository`, `NotificationRepository`, `NotificationDispatcher` và `AssignJobService` được khởi tạo trong hàm factory `create_app(config)` và lưu trên `app.state`, cung cấp cho endpoint thông qua FastAPI `Depends(...)`. Nhờ đó mỗi test có thể tạo app với DB SQLite riêng hoàn toàn cô lập.

---

## 3. Phản biện thiết kế (Vai: Người phản biện kiến trúc)

### 3.1. Đánh giá SOLID, trừu tượng, quan hệ và điểm nghẽn tải

| Hạng mục kiểm tra | Nhận xét phản biện |
| --- | --- |
| **Single Responsibility (SRP)** | Tốt: tách biệt xác thực JWT (`src/auth/`), ánh xạ HTTP (`src/api/`), luật nghiệp vụ (`src/service/`), truy cập dữ liệu (`src/repository/`) và gửi thông báo (`src/notification/`). |
| **Open/Closed & Dependency Inversion (OCP/DIP)** | Bản thiết kế sơ khai ban đầu nếu để `AssignJobService` gọi trực tiếp hàm ghi SQLite cho bảng `notifications` sẽ vi phạm DIP/OCP khi mở rộng sang Email/SMS ở Tutorial 7. Cần trừu tượng hóa qua `NotificationDispatcher`. |
| **Quan hệ giữa `User`, `Technician`, `RepairJob`** | Hợp lý: `Technician` kế thừa `User` và bổ sung `availability`; một `User`/`Technician` phụ trách `0..*` `RepairJob`; một `RepairJob` phát sinh `0..1` `Notification` cho sự kiện phân công bản đầu. |
| **Điểm nghẽn khi tải tăng** | SQLite chỉ cho phép 1 giao dịch ghi đồng thời tại một thời điểm (`BEGIN IMMEDIATE`). Ở mức demo (100 phiếu, 5 đọc đồng thời, 2 ghi tranh chấp), WAL mode cho phép đọc không chặn ghi và đáp ứng thoải mái `p95 <= 500 ms`. Khi mở rộng hàng trăm ghi/giây, SQLite sẽ trở thành nút cổ chai và cần chuyển sang PostgreSQL với `SELECT ... FOR UPDATE` hoặc conditional update trên bảng có index. |

### 3.2. Đề xuất cải tiến cụ thể & Quyết định Áp dụng / Loại bỏ

| # | Đề xuất cải tiến | Quyết định | Lý do quyết định | Ảnh hưởng tới sơ đồ |
| --- | --- | --- | --- | --- |
| **C-01** | Bổ sung giao diện trừu tượng `NotificationDispatcher` + `NotificationRepository` tiêm vào `AssignJobService` thay vì gọi thẳng SQL trong service. | **Áp dụng** | Tuân thủ DIP/OCP, tách hẳn việc gửi thông báo khỏi logic phân công, dễ kiểm thử bằng mock dispatcher và tạo sẵn điểm cắm cho Strategy Pattern ở Tutorial 7. | Đã cập nhật vào `docs/diagrams/classes.mmd` và `docs/diagrams/assign.mmd`. |
| **C-02** | Dùng `BEGIN IMMEDIATE` + `PRAGMA journal_mode=WAL` + `busy_timeout=5000` kết hợp câu lệnh `UPDATE ... WHERE status='unassigned' AND assignee_id IS NULL` trong cùng một giao dịch thay vì đọc-rồi-ghi tách phiên. | **Áp dụng** | Triệt tiêu hoàn toàn lỗ hổng TOCTOU khi 2 điều phối viên bấm giao đồng thời (`NFR-02`) và khi kỹ thuật viên vừa chuyển `BUSY` ngay trước thời điểm ghi (`FR-04`). | Đã cập nhật rõ bước `BEGIN IMMEDIATE` và nhánh `rowcount == 0` trong `docs/diagrams/assign.mmd`. |
| **C-03** | Triển khai mô hình Transactional Outbox + worker riêng (hoặc hàng đợi Redis/Celery) để bảo đảm giao tin ngay cả khi tiến trình máy chủ sập sau commit. | **Loại bỏ cho bản MVP** | Phạm vi vận hành Phần 5 & 12 yêu cầu chạy cục bộ với SQLite và `FastAPI BackgroundTasks`, không kéo thêm hạ tầng broker ngoài; giới hạn khi tiến trình dừng được ghi rõ trong tài liệu thiết kế và `README.md`. | Giữ nguyên `BackgroundTasks` trong `assign.mmd` kèm ghi chú giới hạn. |

### 3.3. Xác nhận ánh xạ thành phần trong luồng phân công sang ranh giới kỹ thuật

| Thành phần trong `assign.mmd` | Lớp / Mô-đun triển khai tương ứng |
| --- | --- |
| Trình duyệt (UI cùng nguồn) | `src/static/index.html`, `src/static/app.js`, `src/static/styles.css` |
| API Router & JWT Auth | `src/api/job_router.py`, `src/auth/security.py`, `src/main.py` (validation exception handler `422 -> 400`) |
| `AssignJobService` | `src/service/job_service.py` (`AssignJobService.assign`) |
| `SQLAlchemyJobRepository` | `src/repository/job_repository.py` (`JobRepository`, `SQLAlchemyJobRepository.assign_job_atomic`) |
| SQLite (WAL + `BEGIN IMMEDIATE`) | `src/db/database.py`, `src/db/models.py` |
| `BackgroundTasks` & `ChannelNotificationDispatcher` | `src/notification/dispatcher.py`, `src/repository/notification_repository.py` |
| `NotificationStrategy`, `InAppNotificationStrategy`, `EmailNotificationStrategy` | `src/notification/strategy.py`, `src/repository/notification_repository.py` (`EmailOutboxRepository`) |
| `NotificationStrategyFactory`, `get_notification_strategy` | `src/notification/factory.py` (chọn kênh bên ngoài `AssignJobService` theo OCP/DIP) |

---

## 4. Cập nhật Thiết kế Tutorial 7 — Mở rộng kênh nhận tin (Strategy + Factory thống nhất 5 thành viên)

- **Đồng bộ sai lệch trước đó (`D-02`, `D-03`):** `docs/diagrams/assign.mmd` đã được cập nhật đúng thứ tự kiểm tra `JOB_ALREADY_ASSIGNED` ngay sau khi đọc phiếu (khớp `spec_assign_job.md` §3 và `src/repository/job_repository.py`), đồng thời ghi nhận `PRAGMA busy_timeout=10000`.
- **Thiết kế thống nhất theo Hình 2 của Người 4 (`docs/diagrams/classes.mmd`, `docs/diagrams/assign.mmd`, `docs/diagrams/use-case.mmd`):**
  1. Bổ sung cột `users.notification_channel` (`VARCHAR(32) NULL`, migration tự động an toàn trong `init_db`, tài khoản cũ giữ nguyên `NULL` và đọc thành `in_app`) và bảng `email_outbox` cho hộp thư email thử nghiệm cục bộ.
  2. `create_app()` tạo hai Strategy (`InAppNotificationStrategy`, `EmailNotificationStrategy`), đăng ký `in_app` và `email` trong `NotificationStrategyFactory`, rồi tiêm Factory vào `ChannelNotificationDispatcher` (cài đặt `NotificationDispatcher`).
  3. `AssignJobService` giữ nguyên phụ thuộc vào `JobRepository` và `NotificationDispatcher`, giữ nguyên chữ ký công khai `assign(actor, job_id, assignee_email, schedule_task) -> RepairJob`, không có nhánh `if` chọn kênh. `assign_job_atomic()` đọc `notification_channel` trong cùng giao dịch phân công và trả kèm trong `RepairJob.assignee_notification_channel` để truyền vào tác vụ nền.
  4. Khi thêm kênh thứ ba (ví dụ `sms`), chỉ cần viết Strategy mới và gọi `factory.register("sms", ...)` — không sửa `AssignJobService` (đã chứng minh bằng `test_ocp_adding_third_channel_requires_zero_changes_to_assign_job_service`).
- **Tài liệu Seminar tổng hợp 5 thành viên:** Lưu tại `docs/seminar/SEMINAR_TONG_HOP_5_NGUOI.md`, `docs/seminar/BANG_DOI_CHIEU_THONG_NHAT.md` và bản chiếu ngoại tuyến `docs/seminar/SLIDE_SEMINAR_A101.html`.

---

*Bàn giao thiết kế đã phản biện sang Hoạt động 3: chốt hợp đồng `spec_assign_job.md` và xây dựng mã nguồn.*
