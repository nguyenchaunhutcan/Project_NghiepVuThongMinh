# Báo cáo cải thiện bảo mật VNxCapital — 25/10/2026

## 1. Phạm vi và cách đọc

Báo cáo mô tả sáu nhóm thay đổi: cổng cơ sở dữ liệu, cookie đăng nhập, khóa JWT, giới hạn yêu cầu, CSRF và thông báo lỗi. Có thêm việc bỏ mật khẩu database cố định trong Compose. Đây là sửa các điểm yếu tìm thấy qua mã nguồn và cấu hình, **không phải kết luận hệ thống đã từng bị xâm nhập**, cũng không phải chứng nhận an toàn tuyệt đối.

Các đoạn “code cũ” lấy từ bản sao ngay trước đợt sửa này, không lấy toàn bộ từ Git HEAD vì workspace đã có nhiều thay đổi trước đó. Các khóa và mật khẩu thật được lược bỏ. Không đưa file `.env` hoặc bản sao database vào repository.

Không chỉnh sửa mô hình ONNX, dữ liệu mô hình, logic optimizer hoặc lịch dự báo thị trường trong đợt này.

## 2. Cổng PostgreSQL và pgweb mở ra mạng ngoài

### Code cũ — `docker-compose.yml`

```yaml
postgres:
  ports:
    - "5432:5432"
pgweb:
  ports:
    - "8081:8081"
```

Không ghi địa chỉ bind khiến Docker công bố cổng trên mọi interface của máy. Nếu firewall hoặc lớp mạng không chặn, người ngoài có thể tiếp cận database và giao diện pgweb. Việc có mật khẩu không thay thế cho việc thu hẹp phạm vi truy cập; pgweb được cấu hình sẵn thông tin kết nối database.

### Code mới

```yaml
postgres:
  ports:
    - "127.0.0.1:5432:5432"
pgweb:
  ports:
    - "127.0.0.1:8081:8081"
```

Backend tiếp tục kết nối PostgreSQL qua mạng nội bộ Docker. Trên máy chủ vẫn truy cập được `localhost:5432` và `http://localhost:8081`. Từ máy khác cần SSH tunnel thay vì mở lại cổng công khai:

```bash
ssh -L 8081:127.0.0.1:8081 user@server
```

Sau đó mở `http://localhost:8081` trên máy cá nhân. Cổng web 80 được giữ để phục vụ web/reverse proxy hiện tại.

### Bỏ mật khẩu database viết cố định

Code cũ đặt cùng mật khẩu đơn giản trực tiếp ở backend, PostgreSQL và URL của pgweb. Code mới đọc chung một biến bắt buộc:

```yaml
# docker-compose.yml
DB_PASSWORD: ${DB_PASSWORD:?Set DB_PASSWORD in .env}
POSTGRES_PASSWORD: ${DB_PASSWORD:?Set DB_PASSWORD in .env}
DATABASE_URL: postgres://postgres:${DB_PASSWORD:?Set DB_PASSWORD in .env}@postgres:5432/equifolio?sslmode=disable
```

```yaml
# application.yml
password: ${DB_PASSWORD}
```

Với database đã khởi tạo, đổi `POSTGRES_PASSWORD` trong Compose **không tự đổi mật khẩu role**. Việc triển khai phải đổi role trong PostgreSQL bằng `ALTER ROLE`, đồng bộ `.env`, rồi tạo lại các container liên quan. Không xóa volume dữ liệu. Mật khẩu mới dùng chuỗi ngẫu nhiên an toàn cho URL; không ghi vào báo cáo.

## 3. Cookie đăng nhập phù hợp HTTPS và localhost

### Code cũ — `AuthController.java`

```java
ResponseCookie.from("access_token", response.token())
    .httpOnly(true)
    .secure(false)
    .path("/")
    .sameSite("Lax")
    // ...
    .build();
```

`HttpOnly` đã có nhưng `Secure` luôn tắt. Trình duyệt có thể gửi cookie qua HTTP nếu người dùng truy cập HTTP cùng host. Ngoài ra, cookie xóa lúc đăng xuất/đổi mật khẩu cần có thuộc tính nhất quán với cookie được tạo.

### Code mới — `BrowserCookiePolicy.java`

```java
public boolean secure(HttpServletRequest request) {
    if (!mode.equals("auto")) return Boolean.parseBoolean(mode);
    return request.isSecure() || !Set.of("localhost", "127.0.0.1", "::1", "[::1]")
        .contains(request.getServerName().toLowerCase(Locale.ROOT));
}

private ResponseCookie cookie(String name, String value,
        HttpServletRequest request, Duration age) {
    return ResponseCookie.from(name, value)
        .httpOnly(true).secure(secure(request))
        .path("/").sameSite("Lax").maxAge(age).build();
}
```

Mặc định `AUTH_COOKIE_SECURE=auto`:

- Host công khai dùng `Secure`, kể cả khi HTTPS kết thúc ở reverse proxy và chặng tới backend là HTTP.
- HTTP trên `localhost`, `127.0.0.1`, `::1` vẫn dùng được để phát triển.
- HTTPS trực tiếp tới backend cũng dùng `Secure`.

Có thể đặt `true` để ép Secure. Chế độ `false` chỉ dành cho môi trường phát triển được kiểm soát; không dùng cho host công khai. Cookie CSRF trên host công khai có tiền tố `__Host-`, không đặt Domain và dùng Path `/` để hạn chế cookie bị ghi đè từ subdomain. Đăng nhập, đăng ký, đăng xuất và đổi mật khẩu dùng chung chính sách cookie.

## 4. Khóa ký JWT không còn giá trị dự phòng công khai

### Code cũ

```yaml
jwt:
  secret: ${JWT_SECRET:<KHÓA_MẶC_ĐỊNH_ĐÃ_CÓ_TRONG_SOURCE>}
```

```java
@Value("${jwt.secret:<KHÓA_MẶC_ĐỊNH_ĐÃ_CÓ_TRONG_SOURCE>}") String secret
```

Nếu triển khai quên đặt biến môi trường, backend vẫn khởi động với khóa ai đọc source cũng biết. Người biết khóa ký có thể tạo token có chữ ký hợp lệ. Các kiểm tra tài khoản/credentialVersion vẫn còn nhưng không thể thay thế việc bảo vệ khóa ký.

### Code mới — `JwtTokenProvider.java`

```yaml
jwt:
  secret: ${JWT_SECRET}
```

```java
@Value("${jwt.secret}") String secret
// ...
if (secret == null || secret.isBlank()
        || secret.getBytes(StandardCharsets.UTF_8).length < 32) {
    throw new IllegalStateException("JWT_SECRET must contain at least 32 bytes");
}
```

Backend từ chối khóa rỗng, khóa ngắn hơn 32 byte và khóa mặc định cũ (so sánh fingerprint SHA-256, không giữ lại khóa đó trong code mới). Thiếu biến cấu hình thì khởi động thất bại. Độ dài không tự bảo đảm độ ngẫu nhiên: người vận hành vẫn phải tạo khóa ngẫu nhiên và giữ bí mật.

Khóa JWT đang chạy đã được kiểm tra là khác khóa mặc định cũ; đợt này giữ nguyên khóa đó để tránh làm mất phiên đăng nhập không cần thiết. Không công bố giá trị khóa. Khi nghi khóa lộ, phải thay khóa; các token ký bằng khóa cũ sẽ hết hiệu lực.

## 5. Giới hạn đăng nhập, đăng ký và chi phí AI

### Code cũ

```java
AuthResponse response = authService.login(request);
// Mỗi yêu cầu hợp lệ về cấu trúc đều có thể chạy xác thực mật khẩu.
```

```java
copilotService.processMessage(userId, message, history);
// Không có hạn mức theo người dùng hoặc giới hạn chat đồng thời ở controller.
```

Không có hàng rào riêng cho việc thử mật khẩu liên tục hoặc gửi nhiều yêu cầu tới nhà cung cấp AI. BCrypt và mỗi lần gọi AI đều tiêu tốn tài nguyên; chat có thể phát sinh phí.

### Code mới — controller và `RequestRateLimiter.java`

```java
limits.login(request.usernameOrEmail(), limits.clientAddress(http));
AuthResponse response = authService.login(request);
```

```java
limits.beginChat(userId);
try {
    return copilotService.processMessage(userId, message, history);
} finally {
    limits.endChat(userId);
}
```

Đoạn chat trên lược bỏ lớp `ResponseEntity` để làm rõ thứ tự kiểm soát. `finally` giải phóng suất chat cả khi nhà cung cấp trả lỗi.

| Thao tác | Giới hạn mặc định |
|---|---|
| Đăng nhập cùng tài khoản + IP | 8 lần / 10 phút |
| Đăng nhập cùng IP | 100 lần / 10 phút |
| Đăng nhập cùng tài khoản qua nhiều IP | 60 lần / 10 phút |
| Đăng ký cùng IP | 5 lần / 30 phút |
| Chat cùng người dùng | 12 lần / phút; 200 lần / 24 giờ |
| Chat đang xử lý cùng người dùng | Tối đa 2 |

Các cửa sổ là **fixed window**, tính từ yêu cầu đầu tiên của khóa đó; 24 giờ không phải reset lúc 0 giờ. Mọi lần thử đăng nhập đều được tính, gồm cả thành công. Danh tính đăng nhập được trim và chuyển chữ thường trước khi băm; bộ đếm không lưu mật khẩu, nội dung chat hay username nguyên văn.

Khi vượt hạn mức trả HTTP 429 và `Retry-After` (giây). Frontend hiển thị thông báo, không tự gửi lại. Có thể chỉnh `AUTH_LOGIN_LIMIT`, `CHAT_MINUTE_LIMIT`, `CHAT_DAY_LIMIT`.

Backend chỉ tin `X-Real-IP` khi địa chỉ kết nối thuộc proxy đã cấu hình bằng `TRUSTED_PROXY_HOST=frontend`; nginx ghi đè header bằng `$remote_addr`. Header tự gửi từ một kết nối không đáng tin không được dùng để lách giới hạn. Nếu còn proxy ngoài nginx, cần cấu hình chuỗi proxy đáng tin đúng thực tế; nhiều người dùng chung NAT/proxy có thể dùng chung hạn mức IP.

**Giới hạn hiện tại:** bộ đếm ở RAM một backend, tối đa 20.000 mục cửa sổ; hết hạn được dọn. Restart làm mất bộ đếm. Khi scale nhiều backend cần chuyển sang kho dùng chung như Redis. Đây chưa phải trần chi phí của tài khoản nhà cung cấp AI; quota/ngân sách ở nhà cung cấp vẫn cần đặt riêng.

## 6. Bật chống giả mạo yêu cầu — CSRF

### Code cũ — `SecurityConfig.java`

```java
.csrf(csrf -> csrf.disable())
```

Web đăng nhập bằng cookie, mà trình duyệt tự đính kèm cookie theo quy tắc của nó. Tắt CSRF làm thiếu một lớp bảo vệ cho thao tác thay đổi dữ liệu. `SameSite=Lax` và CORS đã giảm một số tình huống nhưng không thay thế hoàn toàn kiểm tra CSRF, đặc biệt với bối cảnh cùng site/subdomain.

### Code mới

```java
.csrf(csrf -> csrf.csrfTokenRepository(new BrowserCsrfRepository(cookies)))
```

Backend dùng cookie CSRF HttpOnly và endpoint JSON không cache để cấp token đã mask:

```java
@GetMapping("/csrf")
public ResponseEntity<ApiResponse<Map<String, String>>> csrf(CsrfToken token) {
    return ResponseEntity.ok().header("Cache-Control", "no-store")
        .body(ApiResponse.success(Map.of(
            "token", token.getToken(), "headerName", token.getHeaderName())));
}
```

Luồng frontend trong `frontend/src/services/http.ts`:

1. Trước lần ghi đầu tiên, gọi `GET /api/v1/auth/csrf` với cookie.
2. Lưu token trong RAM, thêm header mà endpoint trả về cho POST/PUT/PATCH/DELETE.
3. Sau đăng nhập/đăng ký/đăng xuất/đổi mật khẩu, bỏ token đã cache để lần ghi tiếp theo lấy lại.
4. Chỉ khi HTTP 403 có `status: CSRF_INVALID`, lấy lại token và thử **tối đa một lần**. Filter đã chặn trước controller nên lần thử này không lặp lại nghiệp vụ đã thực hiện.
5. Không tự thử lại khi lỗi mạng, HTTP 429 hoặc 500; tránh gửi trùng giao dịch.

```ts
let response = await send();
if (response.status === 403 &&
    (await response.clone().json().catch(() => null))?.status === 'CSRF_INVALID') {
  protection = undefined;
  response = await send();
}
```

Wrapper chỉ xử lý đường dẫn nội bộ `/api/v1/`, không gửi token/cookie nội bộ tới endpoint dữ liệu bên ngoài. Các thao tác GET không cần token. Đăng nhập và đăng xuất cũng được bảo vệ. Nếu dùng Postman/script với API ghi dữ liệu, cần lấy cookie + token từ endpoint trên và gửi lại đúng header; chỉ Bearer token không miễn CSRF trong cấu hình hiện tại.

Không đọc cookie CSRF bằng JavaScript vì cookie là HttpOnly. Header phải dùng **token đã mask từ JSON**, không tự lấy giá trị cookie thô. CSRF không chữa được XSS: mã độc chạy trong cùng origin vẫn có thể gọi endpoint lấy token.

Tham khảo cơ chế chính thức: [Spring Security — CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html).

## 7. Không trả chi tiết lỗi nội bộ ra trình duyệt

### Code cũ — `GlobalExceptionHandler.java`

```java
.body(ApiResponse.error("Lỗi hệ thống: " + ex.getMessage()));
```

Exception có thể chứa câu SQL, đường dẫn file, thông tin nhà cung cấp hoặc chi tiết triển khai. Gửi nguyên message giúp người dùng thấy lỗi nhưng cũng vô tình cung cấp dữ liệu nội bộ cho người gọi API.

### Code mới

```java
String id = UUID.randomUUID().toString();
log.error("errorId={} type={} stack={}", id,
    ex.getClass().getName(), Arrays.toString(ex.getStackTrace()));
return ResponseEntity.status(500).header("X-Error-Id", id)
    .body(ApiResponse.error("Hệ thống tạm thời gặp lỗi. Mã hỗ trợ: " + id));
```

Người dùng nhận thông báo an toàn và mã hỗ trợ. Log server có cùng mã, tên loại lỗi và các stack frame; không ghi message tùy ý của exception vào nhánh này. Đây là chủ ý giảm nguy cơ log chứa bí mật, đổi lại phải bổ sung log có kiểm soát ở từng service nếu cần điều tra sâu hơn.

Nhánh `ResponseStatusException` có mã 5xx cũng đi qua bộ xử lý này. `IllegalStateException` trả thông báo xung đột chung. JSON lỗi/kiểu tham số sai trả HTTP 400 dễ hiểu. Validation DTO vẫn có thông báo theo trường; xử lý cả lỗi toàn đối tượng thay vì ép mọi lỗi thành `FieldError`. Lỗi trùng username/email và cập nhật đồng thời vẫn được xử lý riêng ở `AccountExceptionHandler`.

Phạm vi sửa không biến mọi thông báo thành một câu chung: các `IllegalArgumentException` dùng cho validation nghiệp vụ và lý do 4xx chủ đích vẫn được trả cho người dùng. Khi bổ sung service mới, không đặt SQL/bí mật trong các exception được coi là lỗi công khai đó.

## 8. Kiểm chứng và triển khai

### Kiểm tra tự động

| Nhóm | Kết quả |
|---|---|
| Backend: BrowserProtectionTest, CsrfFlowTest, SecurityRoutesTest, AccountRoutesTest, AccountSessionTest, AuthLoginSecurityTest | 24/24 qua |
| Backend: ExceptionPrivacyTest | 3/3 qua |
| Backend: EmbeddedOnnxModelTest | 4/4 qua |
| Frontend: security-api.test.mjs | 5/5 qua |
| Frontend: nhóm test:ui | 14/14 qua |
| Frontend: csrf-http.test.mjs | 3/3 qua |
| Build frontend TypeScript + Vite; build image backend/frontend | Qua; Vite còn cảnh báo chunk lớn, không phải lỗi bảo mật |

Tổng: **31 kiểm tra backend và 22 kiểm tra frontend**. Không chạy toàn bộ mọi integration test của repository; đây là tập kiểm tra nhắm vào phạm vi thay đổi và các hành vi liên quan.

Kiểm tra CSRF dùng cả MockMvc với token/cookie thực do Spring cấp, không chỉ helper `csrf()` của framework. Trường hợp không có token không gọi đến AuthService; token đã mask hợp lệ cho phép đăng nhập; Origin lạ bị chặn. Kiểm tra rate limiter bao gồm tài khoản viết hoa/thường, hết cửa sổ thời gian, cô lập người dùng, giới hạn đồng thời và header proxy giả.

### Kiểm tra trình duyệt Chromium

- `account.browser.cjs`: qua 12 tình huống về tài khoản, mật khẩu, đăng xuất/đăng nhập và mobile; không có lỗi JavaScript trên trang. API trong kịch bản này được mock để kiểm tra giao diện.
- `advisor.browser.cjs`: qua các tình huống giao diện cố vấn, nguồn trích dẫn, dữ liệu không an toàn được hiển thị dạng text, lịch sử chat, lỗi/retry, hủy yêu cầu, mobile và khách chưa đăng nhập. API được mock; không gọi AI trả phí.
- `security-flow.browser.cjs`: **API thật + database sao chép riêng**. Qua đăng ký, cookie HttpOnly, chặn thiếu/stale CSRF, sửa tên qua giao diện, đăng xuất và đăng nhập lại qua giao diện. Không tạo tài khoản thử trong database chính. Container và database validation được dọn sau kiểm tra.

Kiểm tra qua nginx với Host công khai cho cookie CSRF `Secure`, `HttpOnly`, tiền tố `__Host-` và `Cache-Control: no-store`; Host localhost cho cookie HttpOnly không Secure để HTTP local hoạt động. Đây là kiểm tra chính sách cookie sau reverse proxy, **không phải kiểm tra TLS đầu-cuối của tên miền công khai**. Địa chỉ HTTPS công khai trả 403 từ môi trường kiểm tra nên chưa xác minh trọn luồng HTTPS từ bên ngoài.

### Bảo toàn mô hình và dữ liệu

- Đối chiếu SHA-256 của 42 file tài nguyên mô hình và Java optimizer trước/sau: **0 file thay đổi**.
- Lịch dự báo vẫn là `0 30 15 * * MON-FRI`; không chuyển thành chạy 15 phút/lần.
- Đã tạo bản sao PostgreSQL dạng custom dump và bản sao cấu hình riêng, quyền truy cập hạn chế trước khi triển khai. Không thêm chúng vào Git.
- JWT runtime không bị đổi; mật khẩu PostgreSQL được đổi đồng bộ với cấu hình. Volume PostgreSQL được giữ.

### Kết quả trên các container đang chạy

Đã build và triển khai backend/frontend mới, tạo lại PostgreSQL/pgweb bằng cấu hình cổng và mật khẩu mới, sau đó reload nginx.

| Kiểm tra sau triển khai | Kết quả |
|---|---|
| PostgreSQL `127.0.0.1:5432` | Kết nối được |
| PostgreSQL qua địa chỉ mạng không phải loopback của máy | Bị từ chối |
| pgweb `http://localhost:8081` | HTTP 200 |
| pgweb qua địa chỉ mạng không phải loopback của máy | Bị từ chối |
| Đăng nhập tài khoản cũ → lấy `/auth/me` → đăng xuất → `/auth/me` | 200 → 200 → 200 → 401 |
| POST đăng xuất thiếu CSRF | HTTP 403, `CSRF_INVALID` |
| GET dữ liệu lãi suất thị trường công khai | HTTP 200 |
| Cookie CSRF theo Host localhost / host công khai | Đúng chính sách local / Secure |
| 15 tài nguyên mô hình lấy từ JAR đang triển khai | Hash khớp source được bảo vệ |
| Số tài khoản trong database chính | Giữ nguyên 4; tài khoản validation chỉ tạo trong bản sao |

Smoke test trên hệ thống chính chỉ đăng nhập/đăng xuất và đọc dữ liệu; không tạo lệnh tài chính hay đổi hồ sơ. PostgreSQL giữ volume cũ. Mật khẩu kết nối mới nằm trong biến `DB_PASSWORD` của `.env` trên máy chủ (quyền file 0600); các công cụ IDE còn lưu mật khẩu cũ cần cập nhật từ đó. Không sao chép mật khẩu vào issue/chat/báo cáo. Bản sao khôi phục riêng trong thư mục tạm chỉ phục vụ đợt triển khai; không thay thế hệ thống backup định kỳ/ngoài máy chủ.

### Lệnh chạy lại

Máy hiện tại dùng Docker để có Maven/Node. Chạy từ gốc repository; các giá trị dưới đây chỉ dành cho test, không dùng làm khóa production:

```bash
docker run --rm \
  -e JWT_SECRET=test-only-key-012345678901234567890123456789 \
  -v "$PWD/backend:/work" -w /work equifolio-account-backend-check \
  mvn -q -Dtest=BrowserProtectionTest,CsrfFlowTest,SecurityRoutesTest,AccountRoutesTest,AccountSessionTest,AuthLoginSecurityTest,ExceptionPrivacyTest,EmbeddedOnnxModelTest test
```

Nếu chạy Maven trực tiếp trong môi trường đã cài Java 21, dùng cùng danh sách `-Dtest`. Các lệnh frontend tiêu chuẩn sau khi cài dependencies:

```bash
npm run test:security
npm run test:ui
node --test tests/csrf-http.test.mjs
npm run build
```

Không truyền toàn bộ `.env` production vào container test: nó có thể chứa khóa nhà cung cấp AI. Kịch bản `security-flow.browser.cjs` chủ động giới hạn URL validation ở `http://localhost:4180` để tránh chạy nhầm lên web chính.

## 9. Những việc chưa nằm trong đợt này

- MFA, xác minh email, quên mật khẩu bằng token một lần, quản lý/thu hồi từng phiên đăng nhập.
- Tách role database ứng dụng với quyền tối thiểu; hiện ứng dụng vẫn dùng role PostgreSQL hiện có.
- Quota AI dùng chung nhiều backend, ngân sách nhà cung cấp, lưu vết audit có chính sách lưu giữ.
- Kiểm thử xâm nhập đầy đủ, dependency audit toàn bộ, cấu hình TLS/HSTS của lớp proxy công khai và kiểm tra khôi phục backup định kỳ.

Những mục này là phần việc tiếp theo, không được tính là đã hoàn thành trong sáu nhóm thay đổi trên.
