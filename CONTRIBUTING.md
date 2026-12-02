# Đóng góp cho dự án

## Quy trình

1. Tạo hoặc nhận một Issue, ghi mục tiêu và điều kiện hoàn thành.
2. Tạo nhánh từ `main`: `feat/ten-chuc-nang`, `fix/ten-loi` hoặc `docs/ten-tai-lieu`.
3. Thực hiện thay đổi trong phạm vi Issue; bổ sung test khi thay đổi hành vi.
4. Chạy các kiểm tra liên quan, ghi kết quả trong Pull Request.
5. Yêu cầu một thành viên khác review và giải quyết các ý kiến trước khi merge.

## Commit và Pull Request

Dùng tiền tố ngắn như `feat:`, `fix:`, `docs:`, `test:`, `chore:`.
PR nêu vấn đề, kết quả sau thay đổi, cách kiểm tra và ảnh giao diện nếu có.
Không ghi điểm số dự kiến hoặc test chưa chạy thành kết quả đã đạt.

## Quy tắc dữ liệu và model

- Không commit `.env`, token, service account, database dump, `node_modules` hoặc `.venv`.
- Kết quả train mới đặt ngoài source thường xuyên thay đổi; chỉ đưa báo cáo và
  model đã review vào repo. Bundle lớn nên lưu bằng release/artifact storage.
- Báo cáo phải kèm seed, phiên bản phụ thuộc, mốc dữ liệu và cách chia theo thời gian.
- Không đổi thứ tự feature của ONNX mà không cập nhật và kiểm tra parity backend.
- Giữ thông tin tác giả và xuất xứ của dữ liệu, thư viện và mã nguồn kế thừa.

## Kiểm tra

Frontend: `npm run test:security`, `npm run test:ui`, `npm run build`.
Backend: `mvn -B test`. ML: chạy test của các module bị ảnh hưởng.
Những test cần database riêng phải dùng môi trường test tách biệt, không dùng DB thật.
