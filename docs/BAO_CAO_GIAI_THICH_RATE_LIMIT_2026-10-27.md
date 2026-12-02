# Báo cáo giải thích triển khai rate limit VNxCapital

**Ngày lập:** 27/10/2026 · **Đối tượng:** người phát triển và vận hành website

**Kết luận:** bản cũ không bị hỏng toàn bộ chức năng rate limit. Nó đã chặn được một số endpoint nhưng thiếu điểm kiểm soát chung. Bản mới đặt giới hạn ở Nginx cho request đến máy chủ, thêm filter Bucket4j cho API và dùng PostgreSQL để giữ quota AI theo tài khoản.

## 1. Vì sao code cũ chưa chặn được toàn hệ thống?

### 1.1. Kiểm tra được gọi thủ công trong vài controller

Trước thay đổi, backend gọi các hàm tương ứng với từng chức năng:

```java
// Đăng nhập
limits.login(usernameOrEmail, clientIp);

// Đăng ký
limits.register(clientIp);

// Cố vấn AI
limits.beginChat(userId);
```

Những hàm này có tác dụng ở nơi được gọi. Nhưng một request lấy lịch sử danh mục, tối ưu danh mục hay dự báo không tự động đi qua chúng. Chỉ tạo bean `RequestRateLimiter` không làm Spring tự áp dụng nó cho mọi API.

Có thể hình dung bản cũ như sau:

```text
Đăng nhập  → kiểm tra hạn mức → xử lý
Đăng ký    → kiểm tra hạn mức → xử lý
AI         → kiểm tra hạn mức → xử lý
Lịch sử    ──────────────────→ xử lý
Tối ưu     ──────────────────→ xử lý
```

**Nguyên nhân chính: thiếu bộ chặn chung trên đường đi của API**, không phải Spring không hỗ trợ rate limit hoặc hàm kiểm tra luôn trả kết quả sai.

Mã liên quan vẫn còn trong [RequestRateLimiter.java](../backend/src/main/java/com/equifolio/auth/RequestRateLimiter.java). Các kiểm tra đăng nhập, đăng ký và lớp chặn AI cũ được giữ lại.

### 1.2. Nginx chỉ áp dụng giới hạn riêng cho báo giá

Trích yếu cấu hình cũ, bỏ các dòng proxy/header không liên quan:

```nginx
limit_req_zone $binary_remote_addr zone=quote_client:10m rate=5r/s;

location = /api/v1/market/quote {
    limit_req zone=quote_client burst=10 nodelay;
    proxy_pass http://backend:8080;
}

location /api/ {
    proxy_pass http://backend:8080/api/;
}
```

`limit_req_zone` khai báo vùng bộ nhớ và tốc độ. `limit_req` mới áp dụng vùng đó vào request. Tên zone có chữ “api” hay “global” cũng không tự làm nó bao phủ cả website.

Trong cấu hình cũ, chỉ `/api/v1/market/quote` có các directive áp dụng giới hạn. Khối `/api/` và các trang/file tĩnh không có lớp giới hạn chung tại Nginx.

Đã lưu bản cấu hình lấy trực tiếp từ image trước thay đổi tại [nginx-before-global-rate-2026-10-27.conf](security/nginx-before-global-rate-2026-10-27.conf). Cách khai báo và áp dụng zone được mô tả trong [tài liệu Nginx](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html).

### 1.3. IP trước đó có thể là IP Cloudflare

Backend đã chỉ tin header từ proxy nội bộ được cấu hình. Tuy nhiên, Nginx trước đó chưa khôi phục đầy đủ IP khách từ Cloudflare trước khi gán `X-Real-IP`.

Khi đó nhiều người dùng có thể bị tính vào IP của cùng một máy chủ proxy. Hậu quả là đếm sai hoặc chặn nhầm nhóm người dùng. Đây là vấn đề nhận diện khóa giới hạn; nó không phải nguyên nhân làm mọi endpoint hoàn toàn mất rate limit.

### 1.4. Quota AI cũ ở RAM và chưa phân biệt Free/Pro

`RequestRateLimiter` cũ dùng `Map` trong bộ nhớ, với cửa sổ đếm và số cuộc gọi đang hoạt động. Trước đợt này cấu hình AI mặc định là 12 lượt/phút và 200 lượt/24 giờ, chưa có quota Free 20 lượt/ngày riêng.

Khi backend restart, Map được tạo lại nên số lượt trong bộ nhớ mất. Nếu triển khai nhiều backend, mỗi instance có Map riêng. Bộ đếm trong RAM vẫn có ích để chặn nhanh tại một instance, nhưng không đủ làm quota sử dụng AI bền vững theo tài khoản.

## 2. Bản mới đặt các chốt chặn ở đâu?

```text
Trình duyệt / client
        ↓
Nginx: kiểm tra IP, tốc độ và số kết nối
        ↓ nếu được phép
Spring Security: CORS, CSRF, xác thực JWT
        ↓ nếu chưa bị từ chối sớm
ApiRateLimitFilter: bucket IP / user / nhóm API
        ↓ nếu còn token
Controller và service nghiệp vụ
        ↓ riêng endpoint chat AI
Giới hạn AI đang chạy + quota PostgreSQL
        ↓ nếu còn lượt
Gọi dịch vụ AI
```

Request hết hạn mức dừng tại lớp phát hiện, trả HTTP **429 Too Many Requests**. Nó không tiếp tục tới phần công việc phía sau lớp đó.

Các phản hồi có ý nghĩa khác nhau:

| Mã | Ý nghĩa |
|---|---|
| 401 | Chưa đăng nhập hoặc phiên không hợp lệ |
| 403 | Không đủ quyền hoặc yêu cầu không qua bảo vệ CSRF |
| 429 | Đã chạm giới hạn request/lượt sử dụng |

Đăng nhập hợp lệ không đồng nghĩa được gọi vô hạn. Request đã xác thực vẫn chịu bucket tài khoản và quota tương ứng.

## 3. Nginx bảo vệ phần nào?

Nginx là lớp ngoài, có thể từ chối trước khi Spring phải xử lý nghiệp vụ. Trang HTML, ảnh, CSS và JavaScript cũng đi qua lớp này khi được phục vụ từ origin.

| Phạm vi | Tốc độ trên IP | Burst | Tốc độ tổng |
|---|---:|---:|---:|
| Mọi request | 30 request/giây | 120 | 200 request/giây, burst 400 |
| Mọi `/api/` | 10 request/giây | 40 | 80 request/giây, burst 160 |
| Tối ưu, research, dự báo, admin, lịch sử | 2 request/giây | 8 | 10 request/giây, burst 20 |
| Báo giá `/market/quote` | 5 request/giây | 10 | 20 request/giây, burst 20 |

Giới hạn kết nối đang áp dụng là 40/IP chung, 20/IP với API và 8/IP với báo giá. Các giới hạn nhóm được áp dụng đồng thời với lớp ngoài.

### 3.1. Không chỉ khai báo zone mà áp dụng ngay ở server

```nginx
# Khai báo
limit_req_zone $binary_remote_addr zone=edge_client:10m rate=30r/s;
limit_req_zone $server_name zone=edge_global:1m rate=200r/s;

server {
    # Áp dụng chung
    limit_req zone=edge_client burst=120 nodelay;
    limit_req zone=edge_global burst=400 nodelay;
}
```

Nginx sử dụng **leaky bucket**. Các tham số `burst` và `nodelay` cho phép đợt request ngắn trong giới hạn, phù hợp lúc trình duyệt tải nhiều file cùng lúc; vượt khả năng cho phép thì từ chối. Đây không phải thuật toán Bucket4j của Java. [Nguồn: Nginx](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html).

### 3.2. Xử lý đúng cơ chế kế thừa

Nếu một location tự khai báo `limit_req`, Nginx không tự cộng danh sách đó với các `limit_req` ở cấp trên. Vì vậy các location API lặp lại các lớp ngoài qua file include:

```nginx
# rate-limit-api.conf
limit_req zone=edge_client burst=120 nodelay;
limit_req zone=edge_global burst=400 nodelay;
limit_req zone=api_client burst=40 nodelay;
limit_req zone=api_global burst=160 nodelay;
```

Nhờ vậy location báo giá hoặc tác vụ nặng không vô tình làm mất lớp giới hạn chung khi thêm giới hạn riêng. Quy tắc kế thừa này được nêu trong [tài liệu directive limit_req](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html#limit_req).

### 3.3. Đường dẫn chuyển hướng cũng được tính

Lệnh `return 308` trực tiếp có thể hoàn thành request ở giai đoạn rewrite, trước giai đoạn áp dụng rate limit. Bản mới cho request đi qua kiểm tra giới hạn rồi mới chuyển sang named location để trả redirect:

```nginx
location = /index.html {
    try_files /__redirect_index_never_exists__ @home_redirect;
}
location @home_redirect {
    return 308 /;
}
```

Đường dẫn kiểm tra file là tên nội bộ cố định, không phải file cần tạo. Phép thử thực tế đã chứng minh `/index.html` chuyển từ 308 sang 429 khi dồn request.

Các file chính: [nginx.conf](../frontend/nginx.conf), [rate-limit-api.conf](../frontend/rate-limit-api.conf), [api-proxy.conf](../frontend/api-proxy.conf).

## 4. Bucket4j chặn chung API trong Spring như thế nào?

### 4.1. Đăng ký một filter trên chuỗi bảo vệ

Trong `SecurityConfig`:

```java
http.addFilterBefore(jwtAuthenticationFilter,
        UsernamePasswordAuthenticationFilter.class);

http.addFilterAfter(
        new ApiRateLimitFilter(limits, buckets, json),
        JwtAuthenticationFilter.class);
```

Đặt filter sau JWT giúp lấy user ID đã được server xác thực. API khách chưa đăng nhập vẫn được tính theo IP. CORS/CSRF có thể từ chối sớm hơn filter này; các request đó vẫn chịu lớp Nginx phía ngoài.

Filter chỉ bỏ qua URI không thuộc `/api/`. Không cần thêm lời gọi kiểm tra vào từng controller. API mới cũng đi qua filter nếu dùng chuỗi bảo vệ hiện tại.

Trích yếu luồng xử lý:

```java
try {
    buckets.check(clientIp, authenticatedUserId, method, path);
} catch (RateLimitExceededException error) {
    response.setStatus(429);
    response.setHeader("Retry-After", retrySeconds);
    // Ghi thông báo JSON
    return; // Dừng; không gọi controller
}
chain.doFilter(request, response);
```

Xem [ApiRateLimitFilter.java](../backend/src/main/java/com/equifolio/auth/ApiRateLimitFilter.java) và [SecurityConfig.java](../backend/src/main/java/com/equifolio/auth/SecurityConfig.java).

### 4.2. Token bucket là gì?

Một bucket có hai thông số:

- **Capacity:** chứa tối đa bao nhiêu token, quyết định khả năng chịu một đợt gọi nhanh.
- **Refill:** tốc độ nạp lại token theo thời gian.

Một request lấy một token từ mỗi bucket cần áp dụng. Thiếu token ở bất kỳ lớp nào thì request bị từ chối. [Bucket4j](https://github.com/bucket4j/bucket4j) là thư viện Java thực hiện thuật toán token bucket.

Cấu hình tài khoản hiện tại:

```java
Bucket.builder()
    .addLimit(limit -> limit
        .capacity(60)
        .refillGreedy(240, Duration.ofMinutes(1)))
    .build();
```

Ví dụ bắt đầu có 60 token. Nếu gửi dồn mà không chờ đủ thời gian nạp lại, bucket hết thì request kế tiếp bị chặn. Sau 1 giây có thêm khoảng 4 token, nhưng tổng token đang giữ không vượt 60.

**240 token/phút là tốc độ nạp, không phải giới hạn tuyệt đối 240 request trong mọi cửa sổ 60 giây.** Vì còn token ban đầu, bucket này có thể cho phép khoảng 300 request trong 60 giây đầu nếu chỉ xét riêng nó. Các lớp khác vẫn có thể chặn sớm hơn. Hạn mức AI 5/60 giây dùng cơ chế riêng chặt hơn ở phần 5.

### 4.3. Các bucket đang áp dụng

| Khóa | Tốc độ nạp | Dung lượng |
|---|---:|---:|
| IP | 600/phút | 120 |
| Tài khoản | 240/phút | 60 |
| Nhóm tác vụ nặng / tài khoản hoặc IP khách | 30/phút | 10 |
| Nhóm thao tác ghi / tài khoản hoặc IP khách | 60/phút | 15 |

Khóa lấy từ IP đã kiểm tra hoặc user ID trong security context. Client không được tự chọn user ID để tạo bucket mới. Đổi IP vẫn chịu cùng bucket tài khoản. Các endpoint nặng dùng chung ngân sách nhóm; đổi từ tối ưu sang dự báo không tạo lại toàn bộ hạn mức nhóm đó.

Hàm kiểm tra được đồng bộ hóa khi thao tác Map. Mỗi instance giữ tối đa 20.000 key, xóa key không sử dụng sau 15 phút. Không dùng URL tùy ý làm key nên đổi query string liên tục không tự tạo bucket mới.

Xem [ApiTokenBuckets.java](../backend/src/main/java/com/equifolio/auth/ApiTokenBuckets.java). Các tham số chung nằm ở [application.yml](../backend/src/main/resources/application.yml), phần `app.security.api-*`.

## 5. Vì sao quota AI cần PostgreSQL?

Bucket tạm phù hợp để hạn chế tải nhanh. Quota sử dụng AI cần gắn với tài khoản và giữ qua restart, nên bản mới lưu thêm trạng thái vào database.

| Chính sách | Cách áp dụng |
|---|---|
| Mọi gói | Tối đa 5 lượt trong bất kỳ 60 giây liên tiếp |
| Free | 20 lượt/ngày |
| Pro | 200 lượt/ngày |
| Ngày sử dụng | Theo UTC+7; bắt đầu ngày mới lúc 00:00 |
| Gói tài khoản | Đọc từ SubscriptionService phía server |

### 5.1. Bảng lưu những gì?

```sql
CREATE TABLE ai_usage_limits (
    user_id BIGINT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    usage_day DATE NOT NULL,
    day_count INTEGER NOT NULL DEFAULT 0 CHECK(day_count >= 0),
    recent_calls VARCHAR(128) NOT NULL DEFAULT ''
);
```

`recent_calls` chứa các mốc thời gian gọi gần đây, không chứa câu hỏi hoặc câu trả lời AI. Bảng được tạo bằng [migration V22](../backend/src/main/resources/db/migration/V22__persistent_ai_usage_limits.sql).

### 5.2. Một yêu cầu chat được kiểm tra thế nào?

1. Xác định tài khoản đang đăng nhập và gói hiện tại từ server.
2. Bắt đầu transaction, tạo hàng quota nếu chưa có.
3. Đọc hàng của tài khoản bằng `SELECT ... FOR UPDATE`.
4. Nếu `usage_day` khác hôm nay, xem số lượt ngày mới là 0.
5. Nếu đã hết 20 hoặc 200 lượt, trả 429 với thời gian còn lại tới ngày mới.
6. Bỏ các mốc gọi đã ra ngoài 60 giây gần nhất; nếu vẫn có 5 mốc thì trả 429.
7. Nếu được phép, thêm mốc hiện tại, tăng lượt ngày và lưu lại.
8. Commit quota rồi mới gọi phần xử lý AI.

Không cần cron chạy lúc nửa đêm. Hạn mức ngày được tính lại khi có request tiếp theo. Danh sách mốc 60 giây vẫn được kiểm tra độc lập nên qua 00:00 không tạo quyền gọi thêm ngay khi vừa dùng đủ 5 lượt.

### 5.3. Nhiều request cùng lúc có vượt quota không?

Nếu chỉ đọc số lượt rồi ghi lại mà không khóa, hai request có thể cùng thấy còn một lượt và cùng được chấp nhận.

Bản mới dùng transaction và khóa hàng:

```sql
SELECT usage_day, day_count, recent_calls
FROM ai_usage_limits
WHERE user_id = ?
FOR UPDATE;
```

Request giữ khóa được kiểm tra và cập nhật trước; request cùng tài khoản còn lại phải chờ rồi đọc trạng thái mới. Trong kiểm tra PostgreSQL thực tế, 8 request đồng thời chỉ có 5 được chấp nhận, 3 bị từ chối.

### 5.4. Chặn trước hay sau khi gọi AI?

```java
limits.beginChat(userId);
try {
    usage.consume(userId); // Kiểm tra/lưu quota trước
    return copilotService.processMessage(...);
} finally {
    limits.endChat(userId);
}
```

Quota không đạt thì không gọi tiếp `processMessage`. `finally` giải phóng suất xử lý đồng thời kể cả khi quota hoặc dịch vụ AI báo lỗi.

Lượt đã được chấp nhận để xử lý vẫn tính quota nếu dịch vụ AI phía sau thất bại. Request bị quota PostgreSQL từ chối không tăng `day_count`. Đây là hạn mức lượt gọi, không phải chỉ đếm câu trả lời thành công.

Xem [AiUsageLimiter.java](../backend/src/main/java/com/equifolio/copilot/AiUsageLimiter.java) và [CopilotController.java](../backend/src/main/java/com/equifolio/copilot/CopilotController.java).

## 6. IP qua Cloudflare được sửa thế nào?

```nginx
# Các dải IP Cloudflare chính thức được khai báo riêng
set_real_ip_from ...;
real_ip_header CF-Connecting-IP;
real_ip_recursive off;
```

Nginx chỉ dùng header để thay địa chỉ client khi bên kết nối thuộc danh sách tin cậy. Với kết nối trực tiếp không thuộc danh sách, tự gửi `CF-Connecting-IP` không làm đổi danh tính IP. Nginx tiếp tục ghi đè `X-Real-IP` trước khi gửi tới backend.

Không cấu hình tin cậy `0.0.0.0/0` và không tin mọi `X-Forwarded-For` do người gọi gửi. Cách thiết lập nguồn tin cậy được mô tả trong [tài liệu Nginx realip](https://nginx.org/en/docs/http/ngx_http_realip_module.html).

Danh sách hiện tại ở [cloudflare-realip.conf](../frontend/cloudflare-realip.conf), lấy từ nguồn chính thức ngày 27/10/2026. Có [helper cập nhật](../ops/update_cloudflare_realip.py); cập nhật file nguồn xong vẫn cần review và triển khai cấu hình mới.

## 7. Bằng chứng cho thấy bản mới thực sự chặn

### 7.1. Thử tải trên container preview

Các nhóm được thử riêng, mỗi nhóm khởi động lại preview để không dùng chung dư lượng giới hạn của nhóm trước. Đây là request tuần tự gửi rất nhanh, không phải đo sức tải tối đa của production.

| Đường dẫn | Tổng request | Chưa bị chặn | HTTP 429 |
|---|---:|---:|---:|
| `/` | 220 | 123 trả 200 | 97 |
| File JavaScript | 220 | 123 trả 200 | 97 |
| `/index.html` | 220 | 123 trả 308 | 97 |
| API không tồn tại, chưa đăng nhập | 85 | 42 trả 401 | 43 |
| `/api/v1/research/models`, chưa đăng nhập | 25 | 9 trả 401 | 16 |

Tất cả 429 tại lớp này có `Retry-After: 5`. Số request được chấp nhận không nhất thiết bằng đúng burst do vẫn có tốc độ xử lý/nạp lại trong thời gian thử. Thay đổi liên tục header IP giả vẫn không lách được giới hạn.

Nguồn số liệu: [rate-limit-edge-2026-10-27.json](security/rate-limit-edge-2026-10-27.json).

### 7.2. 22 kiểm tra backend/quota đều qua

| Nhóm kiểm tra | Số lượng |
|---|---:|
| Token bucket: nạp lại, đổi IP, nhóm nặng, thao tác ghi | 3 |
| Filter chặn trước handler, trả 429 và Retry-After | 1 |
| Bảo vệ trình duyệt, đăng nhập, proxy header | 4 |
| Quyền truy cập các route | 5 |
| Luồng CSRF | 2 |
| Xử lý lỗi và Retry-After | 3 |
| Quota AI trên PostgreSQL thực | 4 |
| **Tổng** | **22** |

Bốn kiểm tra database xác minh: lượt thứ 6 bị chặn; Free hết 20 lượt vẫn bị chặn khi khởi tạo lại limiter; đổi ngày không xóa giới hạn 60 giây; 8 request đồng thời chỉ chấp nhận 5. Việc đổi Pro/Free cũng không xóa lượt đã dùng.

Test quyền truy cập dùng mock bucket để không bị ngân sách request của chính bộ test che lấp kết quả 401/403/404. Hành vi limiter thật được kiểm tra riêng bằng test bucket/filter, test PostgreSQL và Nginx preview. Không dùng kết quả test quyền truy cập để tự nhận đã kiểm tra mọi lớp limiter trong cùng một request end-to-end.

Nguồn: [rate-limit-tests-2026-10-27.json](security/rate-limit-tests-2026-10-27.json). Không gửi câu hỏi AI thật, không tạo tài khoản hoặc giao dịch thật để thử hạn mức.

### 7.3. Sau triển khai

Trang chủ, HTML ứng dụng và API công khai trả 200. `/auth/me` không có cookie trả 401 như thiết kế. API qua tên miền công khai trả 200 và `nginx -t` hợp lệ. Không thử dồn request trên production đang phục vụ người dùng.

Image đang chạy đã đối chiếu khi lập báo cáo:

```text
Backend:  equifolio-backend:global-rate-20261027
Frontend: equifolio-global-rate-frontend:20261027
```

## 8. Những giới hạn cần hiểu đúng

- **Bucket API chung vẫn ở RAM theo instance.** Nó reset khi backend restart. Quota AI PostgreSQL mới là phần được lưu bền vững; không nên nói mọi bộ đếm đều bền vững hoặc đã dùng Redis.
- **Lớp AI cũ vẫn tồn tại:** 2 cuộc gọi đồng thời/backend, 5/phút và 200/24 giờ trong RAM. Lớp PostgreSQL là giới hạn bổ sung. Vì còn cửa sổ 24 giờ cũ, Pro có thể bị chặn trước mức 200 của ngày mới ngay sau ranh giới ngày.
- **Giới hạn Nginx áp dụng tại origin.** Báo cáo không khẳng định đã cấu hình rule rate limit trong tài khoản Cloudflare. File được CDN trả thẳng từ cache không đi tới origin.
- **Không phải mọi request đều tới đủ mọi lớp.** Request đã bị Nginx, CORS hoặc CSRF từ chối sẽ dừng sớm. Điều quan trọng là nó không đi tiếp vào nghiệp vụ mà không qua lớp bảo vệ phù hợp.
- **Không sửa cơ chế tài chính để thực hiện rate limit.** Không đổi JWT secret, công thức danh mục, model, trạng thái Pro giả lập hoặc các giao dịch của người dùng.

## 9. Có phải đã thêm Spring Cloud Gateway không?

**Chưa thêm Gateway riêng.** Ứng dụng hiện là Spring Boot MVC với một backend sau Nginx. Cơ chế đang triển khai là filter chung của Spring Security kết hợp Bucket4j và quota JDBC/PostgreSQL.

Spring Cloud Gateway có `RequestRateLimiter` riêng, có thể dùng cơ chế token bucket và kho chia sẻ như Redis. Đó là một lựa chọn khác khi kiến trúc cần gateway; không phải dependency tự xuất hiện trong Spring MVC khi chỉ đặt tên class là `RequestRateLimiter`. [Tài liệu Spring Cloud Gateway](https://docs.spring.io/spring-cloud-gateway/reference/spring-cloud-gateway-server-webflux/gatewayfilter-factories/requestratelimiter-factory.html).

**Điểm khác biệt quyết định:** trước đây controller nào nhớ gọi hàm kiểm tra thì mới được chặn; hiện nay Nginx bảo vệ request tới máy chủ, filter buộc API đi qua chính sách chung, còn quota AI được kiểm tra nguyên tử theo tài khoản trước khi gọi dịch vụ AI.
