# 01 — Biên bản khảo sát mô phỏng (Hệ thống điều phối sự cố phòng học A101)

> **Lưu ý về tính chất tài liệu:** Toàn bộ đối thoại dưới đây là **khảo sát mô phỏng** do AI Agent nhập vai lần lượt (BA đặt câu hỏi trước, sau đó chuyển sang các vai liên quan trả lời dựa trên hồ sơ dữ kiện tại Phần 5 của đề bài). Mọi đề xuất kỹ thuật hoặc giả định của Agent được tách biệt rõ khỏi dữ kiện đã cung cấp và **không được coi là phê duyệt của người dùng thật**.

---

## 1. Bối cảnh ban đầu (Lời đề nghị của nhà trường)

> *"Trước giờ học, giảng viên thường báo máy chiếu hỏng qua nhóm chat. Phòng thiết bị muốn biết việc nào chưa có người nhận, ai đang xử lý và có thể báo cho người được giao. Kỹ thuật viên thường đi giữa các phòng, mạng đôi khi yếu. Hệ thống cần phản hồi nhanh."*

---

## 2. Phân vai mô phỏng & Bàn giao

| Vai mô phỏng | Phạm vi xác nhận | Người dùng thật của phần mềm? |
| --- | --- | --- |
| **Đại diện nhà trường** | Mục tiêu ưu tiên, phạm vi bản đầu, giới hạn chưa làm | Không |
| **Điều phối viên** | Nghiệp vụ nhập phiếu, xem toàn bộ, phân công, ngoại lệ khi giao trùng/đổi trạng thái | **Có** (`coordinator`) |
| **Kỹ thuật viên** | Xem phiếu của mình, hộp thư thông báo, ngoại lệ quyền và mạng yếu | **Có** (`technician`) |
| **Phụ trách vận hành** | Môi trường chạy demo cục bộ, dữ liệu giả, kênh thông báo nội bộ | Không |
| **BA** | Đặt câu hỏi làm rõ, chốt quyết định tạm thời, ghi giả định & bàn giao sang `docs/02-requirements.md` | Không (không tạo tài khoản trong app) |

---

## 3. Nhật ký hỏi – đáp khảo sát (BA đặt câu hỏi trước khi đổi vai trả lời)

| Mã | Vai hỏi | Câu hỏi | Vai trả lời | Phản hồi (Dữ kiện nguồn vs. Ngoại lệ) | Quyết định chốt cho bản đầu | Điểm còn mở / Giả định |
| --- | --- | --- | --- | --- | --- | --- |
| **Q-01** | BA | Ưu tiên số một của bản đầu là gì? Giảng viên có trực tiếp đăng nhập tạo phiếu không, và báo cáo cuối ngày có cần ngay không? | Đại diện nhà trường | **[Dữ kiện]** Ưu tiên giao đúng người trước giờ học. Giảng viên vẫn báo qua kênh chat hiện có; trong bản đầu, điều phối viên là người nhập phiếu. Báo cáo cuối ngày để giai đoạn sau. | Bản đầu tập trung 4 luồng cốt lõi: tạo phiếu, xem danh sách, phân công, thông báo nội bộ. Đưa báo cáo cuối ngày vào phạm vi tương lai. Không mở rộng sang lịch học, kho thiết bị hay app di động. | Chưa chốt định dạng báo cáo cuối ngày (PDF/CSV) cho giai đoạn sau. |
| **Q-02** | BA | Khi tạo phiếu sự cố, điều phối viên cần nhập những trường bắt buộc nào? Phiếu mới có trạng thái mặc định ra sao? | Điều phối viên | **[Dữ kiện]** Tạo phiếu gồm: phòng (`room`), tiêu đề (`title`), mô tả (`description`) và mức ưu tiên (`priority`). Phiếu mới chưa có người nhận. | Bắt buộc có `room`, `title`, `description`, `priority`. Trạng thái ban đầu mặc định là `unassigned`, `assignee_id`/`assignee_email` rỗng (`null`). | **[Giả định A-01]** Tập giá trị `priority` gồm `low`, `medium`, `high`, `urgent` (mặc định `medium`). Cần điều phối viên xác nhận danh mục mức độ chính thức. |
| **Q-03** | BA | Quyền xem và quyền sửa/phân công giữa điều phối viên và kỹ thuật viên khác nhau thế nào? Nếu kỹ thuật viên cố tình tự phân công (hoặc gọi API trực tiếp) thì hậu quả là gì? | Điều phối viên & Kỹ thuật viên | **[Dữ kiện — Điều phối viên]** Xem mọi phiếu; chỉ điều phối viên được tạo và giao phiếu. **[Dữ kiện — Kỹ thuật viên]** Chỉ xem phiếu của mình và thông báo của mình; không được giao việc. **[Ngoại lệ & Hậu quả]** Nếu hệ thống chỉ ẩn nút trên giao diện mà không chặn phía máy chủ, kỹ thuật viên có thể gọi API tự nhận việc hoặc cướp phiếu của người khác, làm rối điều phối trước giờ học và sai lệch trách nhiệm xử lý. | Bắt buộc kiểm tra phân quyền (RBAC) ở máy chủ dựa trên JWT đã xác minh. Kỹ thuật viên gọi `POST /jobs/{job_id}/assign` hoặc `POST /jobs` bị từ chối với HTTP `403`, không thay đổi dữ liệu và không phát sinh thông báo. Kỹ thuật viên gọi danh sách phiếu chỉ nhận các phiếu được giao cho chính mình. | **[Giả định A-02]** Bản đầu chưa cần vai trò Admin riêng; dùng đăng nhập cục bộ bằng email + mật khẩu băm cho 2 vai `coordinator` và `technician`. |
| **Q-04** | BA | "Kỹ thuật viên đang sẵn sàng" được xác định bằng cách nào? Nếu kỹ thuật viên An đang sẵn sàng lúc tôi mở danh sách, nhưng chuyển sang bận trước khi tôi bấm giao thì sao? | Điều phối viên | **[Dữ kiện]** Chỉ giao phiếu chưa phân công cho một người đang sẵn sàng. **[Phản hồi tình huống ngoại lệ]** "Hãy kiểm tra lại trạng thái sẵn sàng ngay tại thời điểm bấm giao và báo lỗi để tôi tải lại danh sách, chọn người khác nếu An đang bận." **[Hậu quả nếu xử lý sai]** Nếu tin vào dữ liệu cũ trên trình duyệt, hệ thống sẽ giao việc cho người đang bận ở phòng khác, khiến lớp A101 mất tín hiệu kéo dài không ai kịp sang sửa. | Quy tắc kiểm tra tại thời điểm ghi (write-time validation): lưu trạng thái `availability` (`AVAILABLE` / `BUSY`) của kỹ thuật viên trong DB; khi nhận yêu cầu giao, kiểm tra lại trong giao dịch DB; nếu kỹ thuật viên `BUSY`, từ chối HTTP `409` (`TECH_UNAVAILABLE`), giữ nguyên phiếu `unassigned`, UI tự tải lại danh sách trước khi cho chọn tiếp. | **[Giả định A-03]** Trạng thái `AVAILABLE`/`BUSY` được quản lý như thuộc tính hồ sơ kỹ thuật viên trong DB mẫu; cơ chế kỹ thuật viên tự bật/tắt trạng thái bận sẽ xem xét ở bản sau (khi giao thành công 1 phiếu, trạng thái có tự chuyển sang `BUSY` không? Xem Giả định A-04). |
| **Q-05** | BA | Nếu hai điều phối viên cùng mở một phiếu chưa phân công và bấm giao gần như cùng lúc (cho cùng một người hoặc hai người khác nhau) thì hệ thống phải xử lý thế nào? | Điều phối viên | **[Dữ kiện]** Khi hai người cùng giao cùng một phiếu, chỉ một yêu cầu được thành công. **[Ngoại lệ & Hậu quả]** Nếu cả hai đều thành công (race condition), hai kỹ thuật viên cùng chạy sang phòng A101 gây lãng phí nhân lực trong khi phòng khác bị bỏ trống, hoặc ghi đè khiến người đầu tiên nhận thông báo nhưng không còn đứng tên phiếu. | Thực hiện cập nhật có điều kiện trong một giao dịch nguyên tử (atomic conditional update): chỉ cập nhật khi `status = 'unassigned' AND assignee_id IS NULL`. Yêu cầu đến trước nhận `200`, yêu cầu đến sau không cập nhật được dòng nào và nhận `409` (`JOB_ALREADY_ASSIGNED`), không tạo thêm thông báo. | Cần kiểm chứng bằng kịch bản tranh chấp 10 cặp yêu cầu đồng thời (xem mục tiêu Toàn vẹn). |
| **Q-06** | BA | Khi một yêu cầu phân công bị lỗi (dữ liệu thiếu/sai, không tìm thấy phiếu, email không phải kỹ thuật viên, kỹ thuật viên bận, phiếu đã giao), trạng thái phiếu và hộp thư thông báo phải thế nào? | Điều phối viên & Kỹ thuật viên | **[Dữ kiện & Yêu cầu an toàn]** Mọi trường hợp bị từ chối phải giữ nguyên trạng thái hiện có trong cơ sở dữ liệu và tuyệt đối không gửi thông báo nhầm cho bất kỳ kỹ thuật viên nào. **[Hậu quả nếu xử lý sai]** Thông báo "ma" (phantom notification) làm kỹ thuật viên di chuyển nhầm phòng dù phiếu thực tế chưa giao cho họ. | Chỉ lên lịch gửi thông báo **sau khi** giao dịch cập nhật DB đã commit thành công. Mọi nhánh lỗi (`400`, `401`, `403`, `404`, `409`) trả mã lỗi có cấu trúc `{"code": ..., "message": ...}`, không sửa DB, không tạo thông báo. | Chưa có cơ chế outbox phục hồi nếu tiến trình máy chủ sập giữa lúc commit DB và lúc tác vụ nền ghi thông báo (ghi rõ giới hạn này trong tài liệu thiết kế và README). |
| **Q-07** | BA | Ai là người nhận thông báo khi phân công thành công, và gửi qua kênh nào trong buổi demo? | Phụ trách vận hành & Kỹ thuật viên | **[Dữ kiện — Vận hành]** Dùng dữ liệu giả và chạy cục bộ. Thông báo trong ứng dụng (hộp thư nội bộ) là đủ cho buổi demo. Không gửi email, SMS hay push thật. **[Dữ kiện — Kỹ thuật viên]** Mỗi kỹ thuật viên chỉ xem thông báo của chính mình. | Tạo hộp thư thông báo nội bộ theo từng `recipient_id` trong SQLite, truy vấn qua API có xác thực JWT. Chống ghi trùng bằng khóa duy nhất theo sự kiện (`event_key`). | Kênh Email/SMS/Push thật để lại cho Tutorial 7 (mở rộng với Strategy Pattern). |
| **Q-08** | BA | Kỹ thuật viên di chuyển giữa các phòng hay gặp mạng yếu. Khi mất mạng, kỹ thuật viên cần làm gì và hệ thống bản đầu hỗ trợ đến đâu? | Kỹ thuật viên | **[Dữ kiện]** Muốn xem lại danh sách phiếu đã đồng bộ khi mất mạng; chấp nhận rằng việc ghi dữ liệu (tạo/giao phiếu) bắt buộc phải có mạng. **[Ngoại lệ & Hậu quả]** Nếu mạng chập chờn lúc gửi yêu cầu mà giao diện im lặng hoặc không báo lỗi rõ ràng, người dùng tưởng đã giao thành công dẫn đến bỏ sót sự cố. | Đưa tính năng **xem ngoại tuyến danh sách đã đồng bộ** vào danh sách phát triển sau (theo ranh giới sản phẩm Phần 7). Ở bản đầu, giao diện bắt buộc phát hiện lỗi mạng khi gọi API và hiển thị hướng dẫn thử lại rõ ràng, đồng thời yêu cầu mạng cho mọi thao tác ghi. | **[Giả định A-05]** Bản đầu là ứng dụng web cùng nguồn (HTML/CSS/JS), chưa triển khai Service Worker / IndexedDB offline cache. Cần thông báo rõ giới hạn này cho phòng thiết bị trước buổi demo. |
| **Q-09** | BA | Nhà trường nói "hệ thống cần phản hồi nhanh". Cụ thể cần đo "nhanh" bằng ngưỡng và điều kiện nào để nghiệm thu? | Đại diện nhà trường & Phụ trách vận hành | **[Dữ kiện]** Chưa có con số định lượng chính thức từ nhà trường; cần phản hồi đủ nhanh khi xem danh sách và nhận thông báo trước giờ học trên máy demo cục bộ. | **[Đề xuất của Agent — Giả định thiết kế]** Áp dụng 3 chỉ tiêu đo kiểm từ Phần 8: (1) Hiệu năng đọc danh sách: 100 phiếu, làm nóng xong, `p95` của 100 lần đọc ở mức đồng thời 5 không quá `500 ms`; (2) Toàn vẹn: 10 cặp đồng thời chỉ tạo 1 phân công + 1 thông báo mỗi cặp; (3) Độ trễ thông báo: 20 lần giao hợp lệ, ít nhất 19 thông báo đọc được qua API người nhận trong `5 giây` kể từ HTTP `200`. | Toàn bộ 3 ngưỡng định lượng là **giả định thiết kế** để kiểm chứng kỹ thuật; chỉ công bố đạt khi có kết quả đo thật kèm cấu hình máy. |

---

## 4. Phân tách Dữ kiện nguồn vs. Đề xuất & Giả định của Agent

### 4.1. Dữ kiện đã xác nhận từ hồ sơ (Phần 5)
1. Ưu tiên giao đúng người trước giờ học; giảng viên báo qua kênh hiện có; điều phối viên nhập phiếu; báo cáo cuối ngày để sau.
2. Điều phối viên xem mọi phiếu, tạo phiếu (phòng, tiêu đề, mô tả, mức ưu tiên), chỉ giao phiếu chưa phân công cho một kỹ thuật viên đang sẵn sàng; khi hai người cùng giao cùng một phiếu, chỉ một yêu cầu thành công.
3. Kỹ thuật viên chỉ xem phiếu của mình và thông báo của mình, không được giao việc; mong muốn xem lại danh sách đã đồng bộ khi mất mạng; ghi dữ liệu cần mạng.
4. Vận hành cục bộ với dữ liệu giả; thông báo trong ứng dụng đủ cho demo; không gửi email, SMS, push thật.

### 4.2. Bảng giả định có thể chỉnh sửa của Agent

| Mã | Giả định của Agent | Người cần xác nhận | Hậu quả nếu giả định sai |
| --- | --- | --- | --- |
| **A-01** | Danh mục mức ưu tiên gồm `low`, `medium`, `high`, `urgent` (mặc định `medium`). | Điều phối viên | Phiếu có thể bị gán sai mức khẩn cấp so với quy ước phân loại hiện tại của phòng thiết bị. |
| **A-02** | Xác thực cục bộ bằng JWT (HS256) và mật khẩu lưu dạng băm (PBKDF2-SHA256) với tài khoản mẫu có sẵn; email hỗ trợ miền thử nghiệm `.test`. | Phụ trách vận hành | Nếu triển khai thật trong trường, cần tích hợp SSO/LDAP của nhà trường thay vì tài khoản cục bộ. |
| **A-03** | Trạng thái `AVAILABLE`/`BUSY` lưu trực tiếp trên hồ sơ kỹ thuật viên; trong bản demo không có API tự đổi trạng thái ngoài dữ liệu mẫu (nhưng có thể mở rộng dễ dàng). | Điều phối viên & Kỹ thuật viên | Nếu kỹ thuật viên không tự cập nhật trạng thái bận giữa ngày, điều phối viên có thể thấy danh sách sẵn sàng chưa phản ánh thực tế. |
| **A-04** | Sau khi giao 1 phiếu cho An (`AVAILABLE`), An **vẫn giữ trạng thái `AVAILABLE`** để có thể nhận thêm phiếu khác trong phòng lân cận (và để kiểm thử kịch bản 20 lần giao hợp lệ cho độ trễ thông báo) — chỉ từ chối khi trạng thái hồ sơ là `BUSY`. | Điều phối viên | Nếu quy trình thực tế cấm một kỹ thuật viên giữ đồng thời quá 1 phiếu, cần bổ sung quy tắc tự chuyển `BUSY` hoặc giới hạn `max_active_jobs = 1` ở phiên bản tiếp theo. |
| **A-05** | Bản đầu không lưu cache ngoại tuyến (offline view); khi mất mạng, giao diện hiển thị cảnh báo và hướng dẫn thử lại. | Kỹ thuật viên & Đại diện trường | Kỹ thuật viên đi vào khu vực mất sóng hoàn toàn sẽ chưa xem lại được danh sách phiếu cho đến khi có mạng trở lại. |
| **A-06** | Ba mục tiêu đo kiểm Hiệu năng (`p95 <= 500 ms`), Toàn vẹn (`10/10` cặp đồng thời), và Độ trễ thông báo (`>= 19/20` trong `5s`) được dùng làm chuẩn nghiệm thu kỹ thuật cho bài tập. | Đại diện nhà trường & Phụ trách vận hành | Nếu quy mô triển khai thật lớn hơn 100 phiếu hoặc nhiều hơn 5 kết nối đồng thời, cần đánh giá lại SQLite và chuyển sang PostgreSQL/Redis. |

---

## 5. Ranh giới sản phẩm (Product Scope)

- **Trong phạm vi bản hiện tại (MVP Demo A101):**
  - Đăng nhập cục bộ và kiểm soát truy cập theo vai trò (`coordinator`, `technician`).
  - Tạo phiếu sự cố (điều phối viên).
  - Xem và lọc danh sách phiếu (điều phối viên xem tất cả; kỹ thuật viên chỉ xem phiếu của mình).
  - Phân công phiếu chưa giao cho kỹ thuật viên đang sẵn sàng với chống giao trùng nguyên tử.
  - Hộp thư thông báo nội bộ cho người được giao.
- **Phạm vi phát triển sau (Future Scope):**
  - Xem ngoại tuyến danh sách phiếu đã đồng bộ trên thiết bị kỹ thuật viên.
  - Báo cáo tổng hợp cuối ngày cho phòng thiết bị / nhà trường.
  - Mở rộng kênh gửi thông báo (Email/SMS/Push) theo Strategy Pattern (Tutorial 7).
- **Ngoài phạm vi (Không mở rộng):**
  - Quản lý lịch học, quản lý kho thiết bị, ứng dụng di động gốc (native mobile app).

---

*Bàn giao từ vai BA sang giai đoạn lập bộ yêu cầu: `docs/02-requirements.md`.*
