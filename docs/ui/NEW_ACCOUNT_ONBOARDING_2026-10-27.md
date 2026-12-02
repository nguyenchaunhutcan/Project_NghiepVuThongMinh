# Hướng dẫn bốn bước chỉ cho tài khoản mới

Đã triển khai frontend `equifolio-onboarding-frontend:20261027` và backend `equifolio-backend:onboarding-20261027`.

- Bỏ đoạn giải thích thường trực dưới thanh bước.
- Cả bốn bước là nút. Bấm bước chưa đủ điều kiện đưa đến bước cần hoàn tất thay vì nút im lặng bị vô hiệu hóa.
- Khảo sát chuyển xanh sau khi server lưu khảo sát thành công. Xác nhận phân bổ hiện tại hoàn tất bước 2; xem bản tóm tắt kế hoạch rồi bấm tiếp tục hoàn tất bước 3.
- Bước 4 là **Xác nhận thiết lập**: người dùng bấm Xác nhận hoàn tất, không ghi giao dịch tài chính. Hiện bốn dấu hoàn thành xanh trong khoảng 2,2 giây rồi ẩn.
- Tiến độ lưu trong PostgreSQL theo user_id, không phụ thuộc localStorage. Đổi thiết bị/đăng nhập lại vẫn ẩn nếu đã hoàn tất.
- Migration V21 đánh dấu cả 5 tài khoản có trước triển khai là không cần hướng dẫn. Tài khoản tạo sau triển khai bắt đầu ở bước 0.
- API không nhận userId từ client; chỉ lấy từ phiên xác thực. PUT kiểm tra đúng thứ tự, không cho tự xác nhận bước khảo sát qua API tiến độ. Bước khảo sát chỉ cập nhật sau thao tác lưu khảo sát thật.

Biên dịch Java và TypeScript thành công, migration V21 hoàn tất; container ứng dụng đang chạy, trang trả HTTP 200. Theo yêu cầu dừng kiểm thử trước đó, không chạy bộ test hay tạo tài khoản/giao dịch thật để kiểm thử.

Giữ artifact frontend của bản ETF đã rollback và biên dịch riêng component hướng dẫn bằng `ops/ui/restore-journey.cjs`; không triển khai lại toàn bộ đợt UX đã rollback. Khi build từ source trong tương lai, cần đối chiếu ghi chú rollback trong PRODUCT_GUIDANCE_AND_OPERATIONS_2026-10-27.md.

## Sửa lỗi màn hình trắng khi bấm bước

Lỗi runtime `ReferenceError: React is not defined` xuất hiện khi JSX fragment trong panel bước 2–4 được biên dịch về React.Fragment dù artifact chỉ có namespace q. Đã cấu hình jsxFragmentFactory=q.Fragment và thêm chặn artifact có React chưa được bind. Triển khai frontend equifolio-onboarding-clickfix-frontend:20261027; không sửa backend hay tiến độ.

Tái hiện trước sửa và kiểm tra lại từng bước 1–4 bằng trình duyệt với dữ liệu tài khoản/tiến độ giả lập, chặn request ghi. Sau sửa không ghi nhận pageerror, cả bốn lần bấm đều giữ giao diện hiển thị.
