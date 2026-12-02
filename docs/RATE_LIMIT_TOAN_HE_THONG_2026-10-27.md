# Rate limit toàn hệ thống — 27/10/2026

Đã triển khai backend `equifolio-backend:global-rate-20261027` và frontend `equifolio-global-rate-frontend:20261027`. Giữ nguyên giao diện và dữ liệu danh mục; thêm migration V22 lưu quota AI. Không thêm một service Spring Cloud Gateway vì ứng dụng đang là Spring MVC monolith sau Nginx.

## Các lớp giới hạn

### Nginx: toàn bộ request đến origin

| Phạm vi | Tốc độ/IP | Burst | Giới hạn toàn endpoint/server |
|---|---:|---:|---:|
| HTML, tài nguyên, mọi request | 30 req/s | 120 | 200 req/s, burst 400 |
| Tất cả `/api/` | 10 req/s | 40 | 80 req/s, burst 160 |
| Tối ưu, research, dự báo, admin, lịch sử | 2 req/s | 8 | 10 req/s, burst 20 |
| Báo giá `/market/quote` | 5 req/s | 10 | 20 req/s, burst 20 |

Mỗi lớp API vẫn chịu các lớp ngoài. Giới hạn kết nối: 40/IP chung, 20/IP API, 8/IP báo giá. HTML, ảnh, JS, CSS, robots, sitemap, app và trang công khai đều có lớp ngoài. Redirect đi qua try_files trước named redirect, tránh return ở rewrite phase bỏ qua access limiter. Các lớp limit_req được lặp lại bằng include vì Nginx thay thế danh sách kế thừa khi location khai báo limit_req riêng.

Vượt giới hạn ở Nginx trả JSON 429, Retry-After 5 giây và no-store. API có phản hồi 429 từ backend được giữ nguyên. Các phép thử dồn request chỉ chạy trên container preview, không chạy trên production.

### Spring MVC: Bucket4j 8.21.0

Filter chung nằm sau JWT, trước handler; không đăng ký kép thành servlet filter. Mọi API kể cả public và URL API không tồn tại đều dùng bucket IP. Tài khoản đã xác thực có bucket user độc lập, không lách bằng đổi IP. Các nhóm tác vụ nặng và thao tác ghi có bucket bổ sung.

| Bucket | Tốc độ nạp token | Dung lượng burst |
|---|---:|---:|
| IP | 600/phút (10/s) | 120 |
| User | 240/phút (4/s) | 60 |
| Tác vụ nặng/user hoặc IP khách | 30/phút | 10 |
| Ghi/user hoặc IP khách | 60/phút | 15 |

Đây là token bucket, không phải cam kết chỉ chấp nhận đúng N request trong từng cửa sổ 60 giây: có dung lượng burst ban đầu và token được nạp dần. Bucket tạm ở RAM, tối đa 20.000 key; xóa sau 15 phút không dùng. Restart làm reset bucket chung. Chạy nhiều instance cần kho bucket phân tán; hệ thống hiện chạy một backend. Giới hạn đăng nhập và đăng ký trước đây vẫn được giữ.

Cấu hình chung tại `application.yml` phần app.security, bean trong SecurityConfig; chính sách nhóm API tại ApiTokenBuckets. Không bỏ qua tài khoản admin.

### Cố vấn AI

- Tối đa **5 lượt trong bất kỳ 60 giây liên tiếp** theo tài khoản, kể cả Pro.
- Free **20 lượt/ngày**, Pro giữ **200 lượt/ngày**.
- Ngày theo UTC+7 (Asia/Ho_Chi_Minh), reset lúc 00:00. Dữ liệu recent_calls và day_count lưu PostgreSQL, row lock cập nhật nguyên tử; restart, đổi thiết bị hoặc gọi đồng thời không reset/lách quota này.
- Gói lấy từ SubscriptionService phía server, không tin plan do client gửi. Nâng/hạ gói không xóa số lượt đã dùng.
- Quota tính trên lượt được chấp nhận vào xử lý AI, trước khi gọi dịch vụ AI; gọi thất bại ở dịch vụ AI vẫn tính lượt. Request bị từ chối bởi quota không tăng day_count.
- Giữ giới hạn 2 cuộc gọi đồng thời/backend hiện có. Lớp RequestRateLimiter cũ còn giới hạn 5/phút và 200/24h/tài khoản trong RAM; đây là lớp chặn bổ sung, không thay thế quota PostgreSQL, nên có thể chặn Pro sớm hơn ngay sau ranh giới ngày.
- Vượt quota trả 429 kèm Retry-After; khóa database hoặc lỗi lưu quota không tiếp tục gọi AI.

## IP thật qua Cloudflare

Nginx chỉ tin CF-Connecting-IP nếu kết nối đến từ danh sách CIDR Cloudflare chính thức. Truy cập trực tiếp không thể chọn IP bằng CF-Connecting-IP hoặc X-Real-IP tự gửi. Nginx ghi đè X-Real-IP và X-Forwarded-For trước khi proxy; backend chỉ tin X-Real-IP từ container frontend đã cấu hình.

Danh sách lấy từ https://www.cloudflare.com/ips-v4 và https://www.cloudflare.com/ips-v6 ngày 27/10/2026. Có helper `ops/update_cloudflare_realip.py` để cập nhật nguồn sau này; cần review, build/deploy để áp dụng. Không cấu hình rule tài khoản Cloudflare hoặc tự nhận đã có quota cho request được CDN trả từ cache không tới origin.

## Kiểm chứng và bằng chứng

22 kiểm tra liên quan đều qua: Bucket4j refill/đổi IP/khách/nhóm nặng/ghi; filter trả 429 trước handler; bảo vệ đăng nhập/CSRF/quyền truy cập và lỗi; PostgreSQL kiểm tra 5/60s, Free 20/ngày, khởi tạo lại limiter không mất quota, đổi gói, ranh giới ngày và đồng thời 8 yêu cầu chỉ chấp nhận 5.

Nginx preview: root, file JS, redirect, API chung và API nặng đều chuyển sang 429 khi dồn request; Retry-After=5. Thay đổi liên tục header IP giả vẫn bị chặn. Kết quả tại `docs/security/rate-limit-edge-2026-10-27.json`; test counts tại `docs/security/rate-limit-tests-2026-10-27.json`.

Sau triển khai: trang chủ/app HTML/API công khai 200, auth/me không cookie 401, tên miền công khai gọi API 200, nginx -t thành công. Không gửi yêu cầu AI thật hoặc tạo tài khoản/giao dịch để thử. Database/container thử đã được xóa; chỉ dọn cache build và bản copy jar tạm, không xóa volume dữ liệu hay image rollback. Không commit/push.

GitNexus impact đã chạy trước thay đổi các symbol liên quan: exception LOW; controller/bean filter UNKNOWN do không có đủ caller trong index, đã đối chiếu đăng ký Spring và kiểm tra HTTP. Không đổi JWT secret, role, tính toán danh mục hay model.

## Tài liệu kỹ thuật đã đối chiếu

- Spring Cloud Gateway RequestRateLimiter: https://docs.spring.io/spring-cloud-gateway/reference/spring-cloud-gateway-server-webflux/gatewayfilter-factories/requestratelimiter-factory.html
- Bucket4j: https://github.com/bucket4j/bucket4j
- Cloudflare headers: https://developers.cloudflare.com/fundamentals/reference/http-headers/
