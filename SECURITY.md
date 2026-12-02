# Báo cáo vấn đề bảo mật

Không mở Issue công khai có chứa mật khẩu, token, dữ liệu người dùng hoặc cách
khai thác chi tiết một hệ thống đang hoạt động.

Nếu GitHub cung cấp nút **Security → Advisories → Report a vulnerability**,
hãy gửi báo cáo riêng tại đó. Nếu chưa có kênh này, liên hệ riêng với chủ repo
`nguyenchaunhutcan` trước khi chia sẻ chi tiết nhạy cảm.

Báo cáo nên ghi phiên bản/commit, thành phần bị ảnh hưởng, bước tái hiện và tác động.
Nhóm xác nhận và xử lý theo khả năng của dự án; chưa công bố SLA bảo mật.

Chỉ dùng `.env.example` làm mẫu cấu hình. Tạo secret riêng cho từng môi trường,
thay khóa nếu vô tình công bố, và không dùng database production để chạy test.
