# Rà soát bảo mật ngày 27/10/2026

> Cập nhật sau rà soát: đã xử lý và triển khai các thay đổi trong [báo cáo khắc phục ngày 27/10](BAO_CAO_KHAC_PHUC_BAO_MAT_2026-10-27.md). Phần dưới giữ kết quả tại thời điểm kiểm tra trước bản vá. Pro giả lập được giữ theo yêu cầu của chủ dự án.

Phạm vi: đọc source workspace hiện tại (gồm thay đổi chưa commit), đối chiếu báo cáo 23/10 và 25/10; kiểm tra container, header HTTP/HTTPS và npm audit. Không sửa cấu hình runtime, không tạo tài khoản hoặc giao dịch, không gọi AI trả phí. Đây là rà soát có giới hạn, chưa phải pentest hay audit dependency backend đầy đủ.

## Kết quả cần xử lý

1. **Ưu tiên cao — đặc quyền database quá rộng.** Compose đặt backend `DB_USER=postgres`; runtime cũng xác nhận giá trị này. Truy vấn pg_roles xác nhận postgres là superuser. Nếu backend bị khai thác, quyền DB vượt xa nhu cầu ứng dụng. Tách role runtime tối thiểu, role migration riêng; không chỉ đổi tên user.
2. **Ưu tiên cao khi thu phí thật — bật thanh toán giả lập trên hệ thống hiện tại.** Runtime `BILLING_DEMO_ENABLED=true`. `SubscriptionController` nhận `success` từ client; `SubscriptionService.checkout()` cấp thêm 30 ngày Pro nếu true, chỉ yêu cầu user đã đăng nhập, CSRF và UUID idempotency. Đây là chức năng demo có chủ ý, không phải bypass role admin; nhưng không bảo vệ doanh thu nếu coi Pro là trả phí thật. Tắt demo ở môi trường kinh doanh; thanh toán thật phải xác minh phía server. Chưa gửi checkout trên DB chính.
3. **Ưu tiên vừa — khuếch đại request qua quote công khai.** GET `/api/v1/market/quote` được permitAll; đi qua `MarketService.getLiveQuote()` đến `DnseMarketDataService.fetchLiveQuote()`, mỗi lần gửi HTTP ra DNSE với timeout 6 giây, không có cache/rate limit tại đường này trong source/nginx. Có nguy cơ chiếm thread và cạn quota nguồn ngoài. Thêm cache TTL, giới hạn đồng thời/rate và validate ticker. Chưa load test; chưa xác minh mọi rule chống bot tại Cloudflare.
4. **Ưu tiên vừa — dependency cần cập nhật và audit backend.** npm audit theo lockfile báo 2 package: vite high, esbuild moderate. Đây là dependency phát triển; production đang phục vụ bản build qua nginx nên không suy ra các lỗi dev server đang khai thác được trên website. Một số advisory chỉ áp dụng Windows. Backend dùng Spring Boot 3.3.4 và thư viện cũ; chưa chạy scanner backend, chưa kết luận CVE nào có đường khai thác thực tế. Không chạy audit fix tự động.
5. **Ưu tiên vừa — đăng xuất chưa thu hồi token.** AuthController.logout chỉ xóa cookie; không thay credentialVersion hoặc ghi danh sách thu hồi. Token đã bị sao chép vẫn hợp lệ tới hết hạn (cấu hình 24 giờ), trừ khi đổi mật khẩu làm thay credentialVersion. AuthResponse còn trả JWT trong JSON dù cookie HttpOnly đã có; mã cùng origin có thể đọc JSON lúc login. Xem xét bỏ token khỏi response cho web và bổ sung quản lý/thu hồi phiên. Đây là phân tích source, không lấy token tài khoản thật để thử.
6. **Bổ sung hardening — header trình duyệt.** HTTPS domain trả 200; HTTP domain trả 301 tới HTTPS. Phản hồi trang HTTPS chưa có HSTS, CSP hoặc X-Frame-Options. Nginx hiện không cấu hình các header này cho trang HTML. Bổ sung CSP phù hợp, frame-ancestors và HSTS sau khi kiểm tra HTTPS/subdomain. Việc thiếu header tự nó không chứng minh có XSS.
7. **Credential trong source.** application.yml còn giá trị fallback token nhà cung cấp VNAppMob. Không chép token vào báo cáo. Bỏ fallback và thu hồi/đổi ở nhà cung cấp nếu còn dùng; chưa kiểm tra token còn hiệu lực. Đây không phải khóa JWT của ứng dụng.

## Kiểm chứng và giới hạn

- Docker chỉ publish PostgreSQL 127.0.0.1:5432, pgweb 127.0.0.1:8081; backend không publish cổng host.
- API admin/users khi chưa đăng nhập trả 401. POST logout thiếu CSRF trả 403 với CSRF_INVALID, không đi vào nghiệp vụ.
- Source vẫn có BCrypt, kiểm tra credentialVersion, CSRF, rate limit login/chat và kiểm tra quyền admin phía server. Không phát hiện lại bypass demo-password cũ trong login.
- Chạy lại frontend security-api.test.mjs và csrf-http.test.mjs bằng Node container; xem kết quả thực thi trong phiên rà soát.
- Không kiểm chứng lại toàn bộ IDOR bằng hai tài khoản/DB cô lập, chưa audit image/backend đầy đủ, chưa kiểm tra khôi phục backup. Không kết luận hệ thống đã bị xâm nhập hoặc an toàn tuyệt đối.

Nguồn đối chiếu dependency: npm audit registry và [Spring Security Advisories](https://spring.io/security/). Hai báo cáo lịch sử: SECURITY_FIX_REPORT_2026-10-23.md và BAO_CAO_CAI_THIEN_BAO_MAT_2026-10-25.md.
