# Kiểm tra bản repo mới

Kiểm tra ngày 02/12/2026 trên bản snapshot đã tổ chức lại, trước lần push đầu tiên.

| Kiểm tra | Kết quả |
| --- | --- |
| Frontend security tests | 24 test đạt |
| Frontend UI unit tests | 32 test đạt |
| TypeScript + Vite production build | Đạt trên Windows có đường dẫn dấu/khoảng trắng |
| Build trang public bằng `site/build-site.cjs` | Đạt |
| ML smoke tests | 11 test đạt |
| Liên kết nội bộ trong tài liệu mới | Đã kiểm tra tồn tại |
| So sánh mã nguồn nghiệp vụ với snapshot | Không thay đổi; chỉ chỉnh cấu hình đường dẫn Vite |

Môi trường local dùng Node.js 24.19.0 và Python 3.11. CI dùng Node.js 22,
Java 21 và Python 3.11 theo workflow của repo.

Backend chưa chạy test local trong lần tổ chức repo này vì máy chưa có Maven và
Docker daemon chưa hoạt động. Job **Backend unit tests** trên GitHub Actions
là nơi kiểm tra backend với Java 21. Xem kết quả thực tế ở tab Actions theo commit.
Các integration test cần database riêng có thể được bỏ qua khi thiếu biến môi trường.

Các kiểm tra trên không phải lần train lại toàn bộ model, không phải kiểm thử
end-to-end trên database mới và không chứng nhận lại số liệu trong báo cáo kế thừa.
