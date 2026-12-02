# Tài khoản và đăng nhập — 24/10/2026

## Chức năng

- Menu tài khoản có Thông tin tài khoản, Đổi mật khẩu và Đăng xuất.
- Xem họ tên, tên đăng nhập, email, ngày tham gia và điểm khảo sát. Họ tên không bắt buộc.
- Đổi họ tên trực tiếp; đổi tên đăng nhập hoặc email cần mật khẩu hiện tại. Không cho chọn ID người dùng trong yêu cầu.
- Đổi mật khẩu cần mật khẩu hiện tại, mật khẩu mới và xác nhận trên giao diện. Đổi thành công sẽ đăng xuất và mở form đăng nhập lại.
- Form đăng nhập/đăng ký được thiết kế lại, có hiện/ẩn mật khẩu, nhãn gắn với input, hỗ trợ trình quản lý mật khẩu, khóa thao tác khi gửi, giữ focus trong hộp thoại, đóng bằng Escape và dùng được trên điện thoại.
- Bỏ thông tin demo điền sẵn và nút lộ mật khẩu demo trên form.

## Quy tắc mật khẩu và dữ liệu

Mật khẩu đăng ký/đổi mới phải có ít nhất 12 ký tự Unicode và không quá 72 byte UTF-8 để tránh giới hạn cắt chuỗi của BCrypt. Không tự cắt mật khẩu hoặc loại khoảng trắng của mật khẩu. Mật khẩu cũ ngắn hơn vẫn đăng nhập được để người dùng vào đổi; không tự sửa mật khẩu tài khoản hiện có.

Khi đổi mật khẩu, tăng `credential_version`. JWT mới chứa phiên bản này và bộ lọc xác thực so sánh với cơ sở dữ liệu ở mỗi yêu cầu. JWT cũ chưa có trường này được hiểu là phiên bản 0: tiếp tục dùng được trước khi đổi mật khẩu và bị vô hiệu hóa sau đó. Đổi tên đăng nhập không làm token bị gắn nhầm tài khoản vì xác thực dùng ID.

Flyway V16 thêm `display_name`, `credential_version`, `row_version`; có chỉ mục unique không phân biệt hoa/thường cho tên đăng nhập/email. `row_version` chống ghi đè khi cập nhật đồng thời, kể cả hai yêu cầu đổi mật khẩu. Hash và các phiên bản nội bộ không trả về JSON hồ sơ. Các lỗi xung đột tài khoản có thông báo riêng và không lộ SQL.

API mới: GET `/api/v1/account/me`, PUT `/api/v1/account/profile`, POST `/api/v1/account/password`. Các route đều cần xác thực; ID lấy từ principal, không lấy từ payload.

Email hiện là thông tin đăng nhập, chưa có bước gửi thư xác minh hoặc khôi phục mật khẩu bằng email. Không hiển thị nút khôi phục giả khi chưa có dịch vụ gửi thư.

## Kiểm tra

- 23 bài Java qua: đăng nhập cũ, chống mật khẩu cố định vượt hash, giới hạn mật khẩu, Unicode/BCrypt, đổi thông tin, quyền truy cập, xung đột tên và vô hiệu hóa token cũ.
- 14 bài frontend qua: các kiểm tra hiện có và kiểm tra chính sách mật khẩu, request cookie, giới hạn ID, phản hồi HTML/validation.
- Chromium qua luồng đăng nhập, đăng ký quá ngắn, hiện mật khẩu, sửa tên, xác nhận mật khẩu khi đổi email, lỗi lưu, xác nhận mật khẩu mới, đăng xuất sau đổi mật khẩu, Escape và hai kích thước màn hình. Không có lỗi JavaScript; không tràn ngang màn 390px.
- Đã thử migration và luồng API thật trên bản sao cơ sở dữ liệu trong container riêng. Tài khoản kiểm tra chỉ được tạo trên bản sao: đăng ký, thay thông tin, đổi mật khẩu, token cũ bị từ chối, mật khẩu cũ không đăng nhập được, email mới không phân biệt hoa/thường đăng nhập được. Điểm khảo sát vẫn giữ nguyên.
- Test API có thể chạy bằng `python3 backend/tests/account-api-smoke.py` với backend thử ở cổng 18080 và cơ sở dữ liệu dùng để thử. Không chạy script này lên production.
- Browser test: `frontend/tests/account.browser.cjs`, cần Chromium và playwright-core. Có thể đặt `PLAYWRIGHT_MODULE`, `CHROMIUM_PATH`, `ACCOUNT_UI_URL`, `SCREENSHOT_DIR`.

Thay đổi này cần redeploy backend/frontend. Không chỉnh sửa hoặc train lại model thị trường; kiểm tra SHA256 tài nguyên model trước/sau triển khai.

## Kết quả triển khai

Đã build và cập nhật backend/frontend, giữ database đang dùng. Flyway V16 hoàn tất trên production. Đã kiểm tra qua Nginx: người chưa đăng nhập không đọc được tài khoản, tài khoản demo hiện có vẫn đăng nhập bằng mật khẩu cũ, API hồ sơ mới trả đúng dữ liệu và không có trường hash/phiên bản nội bộ. Bundle frontend mới đã được phục vụ.

15 tài nguyên model được đối chiếu SHA256 cả trong source và trong JAR mới: giữ nguyên toàn bộ. Backend đã khởi động lại để nhận chức năng tài khoản; không train hay thay model. Các container thử và database thử đã được dừng/xóa; bốn service chính đang chạy.
