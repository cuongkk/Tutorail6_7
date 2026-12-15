# language: vi
Tính năng: Phân công phiếu sự cố phòng học (POST /jobs/{job_id}/assign)
  Để đảm bảo sự cố phòng học được giao đúng kỹ thuật viên sẵn sàng trước giờ học
  Là một điều phối viên
  Tôi muốn phân công phiếu chưa có người nhận cho một kỹ thuật viên đang AVAILABLE
  Và đảm bảo mọi trường hợp lỗi đều giữ nguyên dữ liệu và không tạo thông báo sai.

  Bối cảnh:
    Giả sử hệ thống có dữ liệu mẫu hợp lệ gồm hai điều phối viên, kỹ thuật viên An (an@example.test) đang AVAILABLE, kỹ thuật viên Chi (chi@example.test) đang AVAILABLE, kỹ thuật viên Bình (binh@example.test) đang BUSY
    Và phiếu máy chiếu phòng A101 (job_id "11111111-1111-4111-8111-111111111111") đang ở trạng thái "unassigned" chưa có người nhận
    Và phiếu phòng C302 (job_id "33333333-3333-4333-8333-333333333333") đã ở trạng thái "assigned" cho Chi (chi@example.test)

  # Liên kết: FR-04, FR-05, FR-06, US-03, spec_assign_job.md (HTTP 200)
  Kịch bản: Điều phối viên phân công thành công phiếu A101 cho kỹ thuật viên An đang sẵn sàng
    Giả sử điều phối viên đã đăng nhập với JWT hợp lệ
    Và phiếu A101 đang ở trạng thái "unassigned" với assignee_email rỗng
    Và An (an@example.test) đang có trạng thái AVAILABLE
    Khi điều phối viên gửi POST /jobs/11111111-1111-4111-8111-111111111111/assign với {"assignee_email": "an@example.test"}
    Thì API trả về mã HTTP 200 với nội dung {"job_id": "11111111-1111-4111-8111-111111111111", "assignee_email": "an@example.test", "status": "assigned"}
    Và khi đọc lại từ kết nối cơ sở dữ liệu mới, phiếu A101 có status là "assigned" và assignee_email là "an@example.test"
    Và hộp thư thông báo của An có đúng 1 thông báo mới cho phiếu A101
    Và danh sách phiếu cũng như hộp thư của Chi không hiển thị phiếu A101

  # Liên kết: FR-04, US-03, spec_assign_job.md (HTTP 409 — TECH_UNAVAILABLE)
  Kịch bản: Từ chối phân công khi kỹ thuật viên không sẵn sàng (BUSY)
    Giả sử điều phối viên đã đăng nhập với JWT hợp lệ
    Và một phiếu sự cố mới đang ở trạng thái "unassigned"
    Và Bình (binh@example.test) đang có trạng thái BUSY
    Khi điều phối viên gửi POST /jobs/{job_id}/assign với {"assignee_email": "binh@example.test"}
    Thì API trả về mã HTTP 409 với mã lỗi "TECH_UNAVAILABLE" và thông điệp "Kỹ thuật viên đang bận"
    Và trong cơ sở dữ liệu, phiếu đó vẫn ở trạng thái "unassigned" với assignee_email rỗng
    Và hộp thư thông báo của Bình không có thông báo mới nào

  # Liên kết: FR-01, FR-04, US-03, spec_assign_job.md (HTTP 403 — FORBIDDEN)
  Kịch bản: Từ chối khi kỹ thuật viên cố gắng tự phân công phiếu (kể cả gọi API trực tiếp)
    Giả sử kỹ thuật viên An (an@example.test) đã đăng nhập với JWT hợp lệ nhưng mang vai trò "technician"
    Và một phiếu sự cố mới đang ở trạng thái "unassigned"
    Khi An gửi trực tiếp POST /jobs/{job_id}/assign với {"assignee_email": "an@example.test"}
    Thì API trả về mã HTTP 403 với mã lỗi "FORBIDDEN"
    Và trong cơ sở dữ liệu, phiếu đó vẫn ở trạng thái "unassigned" với assignee_email rỗng
    Và hộp thư thông báo của An không có thông báo mới nào

  # Liên kết: FR-01, FR-04, spec_assign_job.md (HTTP 401 — UNAUTHORIZED)
  Kịch bản: Từ chối khi thiếu hoặc sai JWT xác thực
    Giả sử người gọi không đính kèm header Authorization hợp lệ (hoặc dùng JWT giả mạo)
    Và một phiếu sự cố mới đang ở trạng thái "unassigned"
    Khi người gọi gửi POST /jobs/{job_id}/assign với {"assignee_email": "an@example.test"}
    Thì API trả về mã HTTP 401 với mã lỗi "UNAUTHORIZED"
    Và trong cơ sở dữ liệu, phiếu đó vẫn ở trạng thái "unassigned"
    Và không có thông báo mới nào được tạo

  # Liên kết: FR-04, spec_assign_job.md (HTTP 400 — INVALID_REQUEST)
  Kịch bản: Từ chối với mã 400 (không trả 422) khi thiếu hoặc sai định dạng dữ liệu yêu cầu
    Giả sử điều phối viên đã đăng nhập với JWT hợp lệ
    Và một phiếu sự cố mới đang ở trạng thái "unassigned"
    Khi điều phối viên gửi POST /jobs/{job_id}/assign với nội dung thiếu trường assignee_email hoặc email sai định dạng
    Thì API trả về mã HTTP 400 (không phải 422) với mã lỗi "INVALID_REQUEST"
    Và trong cơ sở dữ liệu, phiếu đó vẫn ở trạng thái "unassigned"
    Và không có thông báo mới nào được tạo

  # Liên kết: FR-04, spec_assign_job.md (HTTP 400 — INVALID_JOB_ID)
  Kịch bản: Từ chối với mã 400 (không trả 422) khi job_id không phải UUID hợp lệ
    Giả sử điều phối viên đã đăng nhập với JWT hợp lệ
    Khi điều phối viên gửi POST /jobs/not-a-valid-uuid/assign với {"assignee_email": "an@example.test"}
    Thì API trả về mã HTTP 400 (không phải 422) với mã lỗi "INVALID_JOB_ID"
    Và dữ liệu các phiếu hiện có không bị thay đổi
    Và không có thông báo mới nào được tạo

  # Liên kết: FR-04, spec_assign_job.md (HTTP 404 — JOB_NOT_FOUND)
  Kịch bản: Từ chối với mã 404 khi job_id là UUID hợp lệ nhưng không tồn tại trong hệ thống
    Giả sử điều phối viên đã đăng nhập với JWT hợp lệ
    Và không có phiếu nào mang job_id "99999999-9999-4999-8999-999999999999"
    Khi điều phối viên gửi POST /jobs/99999999-9999-4999-8999-999999999999/assign với {"assignee_email": "an@example.test"}
    Thì API trả về mã HTTP 404 với mã lỗi "JOB_NOT_FOUND"
    Và không có bản ghi phân công hay thông báo mới nào được tạo

  # Liên kết: FR-04, spec_assign_job.md (HTTP 409 — ASSIGNEE_NOT_TECHNICIAN)
  Kịch bản: Từ chối với mã 409 khi email người nhận không thuộc kỹ thuật viên
    Giả sử điều phối viên đã đăng nhập với JWT hợp lệ
    Và một phiếu sự cố mới đang ở trạng thái "unassigned"
    Và email "coord1@example.test" thuộc vai trò điều phối viên (hoặc email không tồn tại trong bảng kỹ thuật viên)
    Khi điều phối viên gửi POST /jobs/{job_id}/assign với {"assignee_email": "coord1@example.test"}
    Thì API trả về mã HTTP 409 với mã lỗi "ASSIGNEE_NOT_TECHNICIAN"
    Và trong cơ sở dữ liệu, phiếu đó vẫn ở trạng thái "unassigned"
    Và không có thông báo mới nào được tạo

  # Liên kết: FR-04, spec_assign_job.md (HTTP 409 — JOB_ALREADY_ASSIGNED)
  Kịch bản: Từ chối với mã 409 khi phiếu đã được giao cho kỹ thuật viên khác trước đó
    Giả sử điều phối viên đã đăng nhập với JWT hợp lệ
    Và phiếu phòng C302 (job_id "33333333-3333-4333-8333-333333333333") đã ở trạng thái "assigned" cho Chi
    Khi điều phối viên gửi POST /jobs/33333333-3333-4333-8333-333333333333/assign với {"assignee_email": "an@example.test"}
    Thì API trả về mã HTTP 409 với mã lỗi "JOB_ALREADY_ASSIGNED"
    Và trong cơ sở dữ liệu, phiếu C302 vẫn giữ nguyên assignee_email là "chi@example.test" và status là "assigned"
    Và hộp thư của An và Chi đều không có thêm thông báo mới

  # Liên kết: FR-04, NFR-02, spec_assign_job.md (Concurrency Integrity)
  Kịch bản: Chống giao trùng khi hai điều phối viên cùng phân công một phiếu đồng thời
    Giả sử hai điều phối viên đều đã đăng nhập với JWT hợp lệ
    Và một phiếu sự cố mới đang ở trạng thái "unassigned"
    Khi hai điều phối viên gửi đồng thời POST /jobs/{job_id}/assign cho An và Chi
    Thì đúng một yêu cầu nhận HTTP 200 và yêu cầu còn lại nhận HTTP 409 với mã lỗi "JOB_ALREADY_ASSIGNED"
    Và trong cơ sở dữ liệu, phiếu chỉ có đúng một người nhận tương ứng với yêu cầu thành công
    Và toàn hệ thống chỉ sinh đúng một thông báo cho phiếu đó và thuộc về đúng người nhận thành công
