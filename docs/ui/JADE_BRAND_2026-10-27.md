# Logo và màu ngọc bích — 27/10/2026

Logo VNxCapital ở thanh bên là link: khách về `/`, phiên đã đăng nhập về `/app/tong-quan` qua setter điều hướng để giữ SPA. Giữ app entry guard kiểm tra cookie. Source Sidebar dùng useAuth; compiled app được vá riêng bằng ops/ui/jade-brand.cjs để giữ giao diện đã rollback trước đây.

Màu nhấn sáng #008b70, nền nhạt #e8f7f3; nút chính gradient #009c7b → #086052 giống trang giới thiệu. Dark mode dùng ngọc bích sáng #2dd4b5. frontend/src/jade.css dùng chung cho build nguồn và overlay artifact. Bản triển khai equifolio-jade-frontend:20261027 kế thừa bản tab-routes, giữ rate limit/nginx/backend.

Kiểm tra Playwright với API mock: 9 tab, Back/Forward, reload không có pageerror; logo khách href / và tài khoản href /app/tong-quan, click thật về tổng quan, palette computed đúng. Logo có vùng bấm cao tối thiểu 32px. Kiểm tra nginx -t và HTTP app sau triển khai.
