# Báo cáo hệ thống EquiFolio / VNxCapital để chuẩn bị phỏng vấn

Ngày khảo sát: **29/10/2026**. Tài liệu dựa trên cấu hình và mã nguồn trong repository, không mặc định mọi cấu hình tùy chọn đang bật trên máy triển khai. Đây là một tài liệu tự học: đọc phần giới thiệu để trình bày ngắn, rồi lần theo các luồng và bằng chứng code để trả lời câu hỏi sâu.

## 1. Giới thiệu dự án trong 60–90 giây

> Dự án của em là một nền tảng theo dõi tài sản và hỗ trợ phân bổ đầu tư cá nhân. Người dùng quản lý tiền mặt, cổ phiếu, vàng và tiết kiệm; hệ thống ghi nhận giao dịch, tính giá trị danh mục và đưa ra đề xuất tái cân bằng. Frontend dùng React và TypeScript. Backend dùng Java 21, Spring Boot và PostgreSQL. Khi triển khai, Nginx vừa phục vụ giao diện đã build, vừa chuyển tiếp các API sang backend trong mạng Docker.
>
> Phần em cần giải quyết không chỉ là CRUD. Giao dịch phải nhất quán giữa số dư và bút toán; dữ liệu thị trường có thể thiếu hoặc chậm; mô hình phải tách quá trình train khỏi suy luận. Backend có transaction và optimistic locking, mô hình mặc định suy luận bằng ONNX trong Java, còn trợ lý AI truy xuất dữ liệu và tài liệu liên quan trước khi sinh câu trả lời. Em cũng xử lý xác thực bằng JWT trong HttpOnly cookie, CSRF, giới hạn request, migration và kiểm tra khả năng khôi phục database.

Điểm cần hiểu để phát triển đoạn giới thiệu: vì sao chọn từng thành phần; một request thực sự đi qua đâu; dữ liệu nào cần nhất quán ngay và dữ liệu nào có thể tính bất đồng bộ; khi có lỗi thì hệ thống trả trạng thái gì.

## 2. Kiến trúc thực tế

```mermaid
flowchart TD
    B[Trình duyệt: React và TypeScript]
    E[Proxy/CDN ngoài nếu được triển khai]
    N[Nginx trong container frontend: cổng 80]
    A[Spring Boot: backend:8080]
    D[(PostgreSQL 16 và pgvector)]
    O[ONNX Runtime Java]
    K[Nguồn giá và dịch vụ Gemini/embedding]
    P[Python: thu thập, train, đánh giá, export]
    W[Python inference worker tùy chọn]
    B --> E --> N
    B -->|Local HTTP| N
    N -->|HTML, JS, CSS| B
    N -->|/api/| A
    A --> D
    A --> O
    A --> K
    P -->|Artifact và metadata model| O
    A -.->|Khi chọn engine native| W
```

Nghiệp vụ chính nằm trong **một ứng dụng Spring Boot**: các package như `auth`, `ledger`, `market`, `optimizer`, `copilot`, `profile`, `forecast`. Cách mô tả phù hợp là backend monolith chia module theo nghiệp vụ, bên trong sử dụng controller/service/repository cùng một số truy vấn JDBC. Việc có nhiều container không tự biến hệ thống thành microservices.

Repository có nhiều tài liệu định hướng. Khi trả lời phỏng vấn, ưu tiên code và cấu hình hiện tại: `pom.xml` dùng Spring Boot **3.5.16**, Java **21**; frontend khai báo React **18.3.1**, TypeScript **5.6.2**, Vite **8.3.5**. Đây là phiên bản khai báo trong repo, không phải kết quả kiểm tra phiên bản container đang chạy.

Bằng chứng: [Compose](../docker-compose.yml), [backend/pom.xml](../backend/pom.xml), [frontend/package.json](../frontend/package.json), [application.yml](../backend/src/main/resources/application.yml).

## 3. Nginx trong dự án làm gì?

### 3.1. Web server cho frontend

React được build thành HTML, JavaScript, CSS và tài nguyên tĩnh. Container cuối của frontend là Nginx, đọc file tại `/usr/share/nginx/html`. Máy production không cần chạy Vite dev server để phục vụ bundle này.

Dockerfile frontend dùng hai stage: Node 22 để chạy `npm ci` và build, sau đó chỉ copy kết quả sang image Nginx. Điều này tách công cụ build khỏi môi trường phục vụ trang.

### 3.2. Reverse proxy cho backend

```nginx
location /api/ {
    include /etc/nginx/rate-limit-api.conf;
    include /etc/nginx/api-proxy.conf;
    proxy_read_timeout 300s;
}
```

Trong `api-proxy.conf`:

```nginx
proxy_pass http://backend:8080;
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $remote_addr;
proxy_set_header X-Forwarded-Proto $forwarded_proto;
```

Trình duyệt gọi `/api/v1/...` trên cùng origin với giao diện. Nginx chuyển request sang tên service `backend`, được Docker DNS phân giải trong mạng Compose. `backend` không phải tên miền mà trình duyệt bên ngoài phải truy cập được. `proxy_pass` ở đây không có URI phía sau nên giữ đường dẫn API.

Lợi ích: một điểm vào cho người dùng, không công khai trực tiếp cổng backend qua Compose hiện tại; tập trung routing, header, nén và giới hạn request. Nginx không xử lý thay transaction, quyền sở hữu danh mục hoặc quyết định đầu tư.

**Reverse proxy** đại diện cho server nhận request; **forward proxy** đại diện cho client đi ra ngoài. Cấu hình này là reverse proxy.

### 3.3. Điều hướng SPA và cache

- `/app/` có `try_files $uri $uri/ /app/index.html`: đường dẫn nội bộ của SPA vẫn mở được khi refresh hoặc truy cập trực tiếp.
- Trang công khai được build riêng; `location /` trả 404 nếu không có tài nguyên, không đưa mọi URL sai vào SPA.
- `/assets/` được cache một năm với `immutable`, phù hợp tài nguyên có hash trong tên file. Build mới tạo tên mới nên không nhầm bundle cũ.
- HTML và các trang đăng nhập/app dùng `Cache-Control: no-store`; không cache dài HTML trỏ tới bundle cũ hoặc trạng thái nhạy cảm.
- Gzip bật với kích thước tối thiểu 1024 byte cho các loại nội dung cấu hình.

### 3.4. Giới hạn tải ở lớp ngoài

Cấu hình có giới hạn theo client và toàn server. Ví dụ lớp ngoài là 30 request/giây/client và 200 request/giây toàn server; API thường thêm mức 10/client và 80 toàn server. API nặng có mức riêng 2/client và 10 toàn server. Có `burst`, giới hạn kết nối, phản hồi 429 và `Retry-After: 5`.

Các mức này là cấu hình chống lạm dụng, **không phải kết quả benchmark** chứng minh hệ thống phục vụ được từng ấy request/giây. Lưu ý Nginx thay danh sách `limit_req` kế thừa nếu location định nghĩa danh sách mới; repo có include để lặp lại giới hạn lớp ngoài.

### 3.5. Header bảo mật, IP thật và HTTPS

Repo đặt CSP, `X-Frame-Options: DENY`, `nosniff` và các header khác. CSP giới hạn nguồn script/kết nối; không thay thế việc xử lý dữ liệu đầu vào và lỗi XSS trong code.

Nginx chỉ tin `CF-Connecting-IP` từ các dải IP Cloudflare được cấu hình, sau đó ghi lại forwarded headers khi proxy vào backend. Backend được cấu hình trusted proxy là frontend. Không nên tin header IP do bất kỳ client nào tự gửi.

**Cấu hình Nginx trong repo chỉ `listen 80`, không có cấu hình certificate hay `listen 443 ssl`.** Vì vậy không nói rằng container này tự kết thúc TLS. Nếu website public có HTTPS qua proxy ngoài, cần kiểm tra cấu hình proxy/chứng chỉ thực tế để biết TLS kết thúc ở đâu và kết nối proxy–origin có được mã hóa hay không. HSTS là chỉ dẫn cho trình duyệt, không tự tạo mã hóa cho kết nối tới origin.

Cấu hình chỉ có một upstream backend; chưa có upstream pool để minh chứng load balancing nhiều replica. Nginx có khả năng cân bằng tải, nhưng không đồng nghĩa dự án đã triển khai nó.

Bằng chứng: [nginx.conf](../frontend/nginx.conf), [api-proxy.conf](../frontend/api-proxy.conf), [rate-limit-api.conf](../frontend/rate-limit-api.conf), [security-headers.conf](../frontend/security-headers.conf), [cloudflare-realip.conf](../frontend/cloudflare-realip.conf), [Dockerfile frontend](../frontend/Dockerfile).

## 4. Một request đi từ giao diện tới database như thế nào?

Ví dụ người dùng mở trang danh mục:

1. Trình duyệt nhận HTML/bundle từ Nginx và chạy React.
2. Frontend gọi `/api/v1/ledger/portfolio-valuation`, gửi cookie cùng request.
3. Nginx áp dụng routing, giới hạn request, rồi proxy sang `backend:8080`.
4. Spring Security đọc JWT, kiểm tra token và người dùng; request được đưa tới controller nếu đủ quyền.
5. Controller lấy user ID đã xác thực, gọi service; service đọc tài khoản và giá qua repository/JDBC cùng các service liên quan.
6. PostgreSQL trả dữ liệu; backend tính kết quả, đóng gói JSON; Nginx chuyển response về trình duyệt.
7. React cập nhật state và render bảng/biểu đồ.

Với request ghi như `POST /ledger/trade`, còn có kiểm tra CSRF và validation trước nghiệp vụ. Không lấy user ID của chủ danh mục từ một giá trị tùy ý phía client để quyết định quyền truy cập.

Trong môi trường dev, Vite trên cổng 5173 proxy `/api` tới backend localhost:8080 hoặc `VNX_BACKEND_URL`. Đây là proxy dev khác với Nginx production.

Bằng chứng: [API frontend](../frontend/src/services/api.ts), [HTTP/CSRF wrapper](../frontend/src/services/http.ts), [Vite config](../frontend/vite.config.ts), [LedgerController](../backend/src/main/java/com/equifolio/ledger/LedgerController.java).

## 5. Backend và tính nhất quán dữ liệu tiền

### Controller, service, repository

Controller nhận HTTP, DTO và validation; service giữ nghiệp vụ; repository cung cấp truy cập entity. Dự án cũng dùng `JdbcTemplate` cho truy vấn, khóa và xử lý dữ liệu tổng hợp cụ thể. Không cần ép mọi SQL phức tạp thành JPA.

Dependency injection giúp service nhận dependency qua constructor hoặc injection của Spring, thuận tiện thay thế khi test. `@Transactional` chỉ thực sự có tác dụng khi lời gọi đi qua proxy tương ứng của Spring; không nên cho rằng cứ thêm annotation là mọi lời gọi nội bộ đều có transaction mới.

### Giao dịch và sổ cái

Các bảng quan trọng gồm `users`, `assets`, `accounts`, `transactions`, `entries`, `savings_deposits`, `portfolio_snapshots`. Account giữ số dư theo tài sản; transaction có nhiều entries để lưu dấu vết nghiệp vụ.

Ví dụ mua 100 cổ phiếu giá giả định 20.000 đồng: giá trị cổ phiếu tăng 2.000.000 đồng, phí theo code mua là 0,1% nên ví giảm 2.002.000 đồng và chi phí ghi nhận 2.000 đồng. Các thay đổi liên quan cần commit cùng nhau hoặc rollback cùng nhau. Đây là ghi nhận trong ứng dụng, không phải bằng chứng đã khớp lệnh tại công ty chứng khoán.

`Entry.amount` có thể là số lượng cổ phiếu hoặc số tiền tùy tài khoản; `monetaryValue` dùng giá trị tiền. Vì vậy không cộng trực tiếp số cổ phiếu với số VND để chứng minh cân bằng. Khi đối soát phải thống nhất đơn vị tiền và tính cả phí/thuế. Cờ `acidBalanced` trong DTO tự nó không chứng minh mọi invariant đã được database cưỡng chế.

### Vì sao dùng BigDecimal?

`BigDecimal` biểu diễn số thập phân và phép làm tròn tường minh, phù hợp tiền/phí hơn việc lưu số dư bằng `double`. Repo dùng `HALF_EVEN` tại nhiều phép tính và cột NUMERIC có precision/scale. Vẫn phải quyết định đơn vị, số chữ số và thời điểm làm tròn; BigDecimal không tự giải quyết các quy tắc đó.

### Hai request mua đồng thời thì sao?

`Account` có `@Version`, tức optimistic locking. Hai transaction đọc cùng version, transaction cập nhật sau sẽ bị phát hiện xung đột thay vì lặng lẽ ghi đè số dư đã đổi. Cần xử lý ngoại lệ và cho người dùng tải lại/thử lại phù hợp; không tự động phát lại lệnh ghi một cách mù quáng.

Annotation này khác `@Transactional`: transaction bảo vệ phạm vi commit/rollback; version giúp phát hiện ghi cạnh tranh. Không tuyên bố rằng mọi conflict đã trả HTTP 409 chỉ vì có `@Version`: cần kiểm tra riêng mapping ngoại lệ optimistic locking trong `GlobalExceptionHandler`.

### Tính toán biểu đồ hiệu suất

Repo có `PreparedPerformanceWorker`: chạy định kỳ, xử lý tập user bị đánh dấu dirty, dùng PostgreSQL advisory transaction lock và transaction `REPEATABLE_READ`. Mục đích là tính trước dữ liệu tốn công, giảm việc tính lại toàn bộ lịch sử trong mỗi request. Có bảng version/generation và cơ chế đánh dấu dirty khi dữ liệu nguồn thay đổi.

Điểm đánh đổi: biểu đồ có thể chậm hơn transaction mới trong một khoảng ngắn; giao diện/API cần phân biệt trạng thái hiện tại, provisional và thời điểm dữ liệu. Không đồng nhất dữ liệu tính sẵn với cache không cần quản lý invalidation.

Bằng chứng: [LedgerService](../backend/src/main/java/com/equifolio/ledger/LedgerService.java), [Account với @Version](../backend/src/main/java/com/equifolio/ledger/Account.java), [Entry](../backend/src/main/java/com/equifolio/ledger/Entry.java), [PreparedPerformanceWorker](../backend/src/main/java/com/equifolio/ledger/PreparedPerformanceWorker.java), [migration hiệu suất](../backend/src/main/resources/db/migration/V14__prepared_portfolio_performance.sql).

## 6. Đăng nhập, JWT, cookie, CSRF và quyền truy cập

### Luồng đăng nhập

1. Frontend lấy CSRF token qua `GET /api/v1/auth/csrf`.
2. Gửi username/email và password bằng POST cùng header CSRF.
3. Backend so sánh password với hash BCrypt; không lưu mật khẩu thuần để so sánh.
4. Backend tạo JWT có thông tin user và credential version, đặt cookie `access_token`.
5. Trình duyệt tự gửi cookie cho các request phù hợp; frontend không cần lưu access token trong localStorage.

Cookie auth là `HttpOnly`, `SameSite=Lax`, có thời hạn và `Secure` theo chính sách. Chế độ auto cho phép HTTP trên loopback được chỉ định; hostname public dùng secure cookie. Một số dữ liệu profile vẫn có thể có trong localStorage, nhưng dữ liệu phía trình duyệt không phải bằng chứng xác thực của backend.

`HttpOnly` ngăn JavaScript đọc trực tiếp cookie; không loại bỏ toàn bộ hậu quả XSS. Cookie tự được trình duyệt gửi nên vẫn cần xử lý CSRF. Frontend lấy CSRF token từ response JSON và gửi header; không cần JavaScript đọc cookie HttpOnly.

Wrapper chỉ tự thử lại request ghi khi server trả đúng `CSRF_INVALID`, tức bị chặn trước controller. Không tự replay mọi POST lỗi mạng vì request trước có thể đã được thực hiện.

### JWT không có nghĩa backend không đọc database

Security config dùng `SessionCreationPolicy.STATELESS`, nhưng JWT filter vẫn tải user và so `credentialVersion` trong token với version hiện tại. Nghĩa là không dùng HTTP session cho đăng nhập, chứ không phải hoàn toàn không có trạng thái server.

Logout vừa xóa cookie vừa gọi thu hồi session của tài khoản bằng thay đổi credential version. Theo contract hiện tại, **logout vô hiệu hóa các token đã cấp của tài khoản**, không chỉ xóa token tại một tab.

### Authentication và authorization

Authentication xác định bạn là ai. Authorization xác định bạn được thao tác dữ liệu nào. Dù đăng nhập hợp lệ, vẫn phải lọc theo owner/user ID trên tài khoản, giao dịch và tài liệu.

Security config cho phép các route auth và GET market công khai; các route khác mặc định cần xác thực, có các route market ghi và `/copilot/key` bị từ chối. CORS chỉ giới hạn origin ở trình duyệt, không thay thế authentication/authorization và không chặn được một client HTTP tùy ý.

Bằng chứng: [SecurityConfig](../backend/src/main/java/com/equifolio/auth/SecurityConfig.java), [JWT filter](../backend/src/main/java/com/equifolio/auth/JwtAuthenticationFilter.java), [AuthService](../backend/src/main/java/com/equifolio/auth/AuthService.java), [cookie policy](../backend/src/main/java/com/equifolio/auth/BrowserCookiePolicy.java), [CSRF repository](../backend/src/main/java/com/equifolio/auth/BrowserCsrfRepository.java), [HTTP wrapper](../frontend/src/services/http.ts).

## 7. PostgreSQL, Flyway và quyền database

PostgreSQL phù hợp dữ liệu quan hệ và các thao tác cần transaction: user–account–transaction–entry. Có unique constraint và index như `(ticker, trade_date)` để tránh bản ghi giá bị nhân đôi và hỗ trợ đọc lịch sử theo mã.

JPA đặt `ddl-auto: validate`: ứng dụng kiểm tra schema, không tự sửa schema production theo entity. Flyway lưu migration có phiên bản, giúp triển khai schema có kiểm soát.

Compose có job `migrate` riêng. Job đợi PostgreSQL healthy, chạy migration bằng tài khoản đủ quyền, sau đó thiết lập tài khoản `equifolio_app`. Backend runtime dùng tài khoản hạn chế và tắt Flyway trong Compose. `application.yml` mặc định bật Flyway; hiểu rằng biến môi trường Compose ghi đè mặc định đó.

Tài khoản ứng dụng có DML trên bảng, không được cấp quyền superuser/DDL như migration user và bị rút quyền trên `flyway_schema_history`. Đây là phân quyền theo vai trò database, **không đồng nghĩa đã có Row Level Security cho từng user ứng dụng**. Quyền truy cập user vẫn cần được kiểm tra ở nghiệp vụ/truy vấn.

HikariCP có maximum pool size 15, minimum idle 5. Pool tái sử dụng kết nối; không phải giới hạn tổng số người dùng ở mức 15. Tăng pool vô hạn có thể làm database quá tải; cần đo thời gian giữ connection và truy vấn chậm trước.

Bằng chứng: [application.yml](../backend/src/main/resources/application.yml), [DatabaseMigrationRunner](../backend/src/main/java/com/equifolio/DatabaseMigrationRunner.java), [schema ban đầu](../backend/src/main/resources/db/migration/V1__init_schema.sql), [Compose](../docker-compose.yml).

## 8. Machine learning: train khác inference

Python trong thư mục `ml/` phục vụ thu thập dữ liệu, xây đặc trưng, train, đánh giá và export artifact. Runtime mặc định theo config là `ml.stock-model=shock-onnx`: backend tạo đặc trưng và dùng ONNX Runtime Java để suy luận.

`NativeRegimeService` có tên dễ gây hiểu nhầm: khi engine là `shock-onnx`, nó chuyển sang `EmbeddedRegimeService`; khi chọn chế độ native thì mới gọi HTTP tới worker cấu hình qua `ml.native-url`. Không nói mọi request mặc định gọi một Python service.

Luồng mặc định:

```text
Giá thị trường đã đủ phiên
  → RegimeMarketData kiểm tra phiên
  → ShockFeatures tạo đặc trưng đúng schema
  → ShockOnnxModel suy luận ONNX
  → Ghi dự báo và trạng thái EMA trong transaction
  → API trả tín hiệu và trạng thái model
```

`EmbeddedRegimeService` kiểm tra phiên hoàn tất, model boundary, fingerprint đầu vào và bundle hash; dự báo có thể trả `STALE_OR_INCOMPLETE_SESSION`, `REFIT_REQUIRED` hoặc unavailable. Lưu dự báo có khóa dòng stream và kiểm tra xung đột khi đã tồn tại dự báo của cùng phiên. Nhờ đó không coi việc suy luận rồi ghi trạng thái là một phép tính thuần không cần quản lý đồng thời.

Các chân trời hỗ trợ trong contract là 20, 60 và 120 phiên. Score của contract có ngữ nghĩa **class-balanced decision scores**, không được mặc định diễn giải là xác suất đã hiệu chỉnh. TAA là tính năng bật riêng và mặc định `false`; không nói hệ thống luôn tự thay tỷ trọng vì tín hiệu model.

Về đánh giá: chuỗi thời gian cần chia theo thời gian/walk-forward; không random split tùy ý. Feature tại thời điểm dự báo chỉ được dùng dữ liệu đã biết. Dự báo nghiên cứu tốt không tự chứng minh lợi nhuận sau phí, thuế và điều kiện thanh khoản.

**Bộ CSV và vốn hóa mới tải là dữ liệu nghiên cứu; tác vụ này không train lại, thay model hay triển khai model mới.**

Bằng chứng: [NativeRegimeService](../backend/src/main/java/com/equifolio/optimizer/NativeRegimeService.java), [EmbeddedRegimeService](../backend/src/main/java/com/equifolio/optimizer/EmbeddedRegimeService.java), [ShockOnnxModel](../backend/src/main/java/com/equifolio/optimizer/ShockOnnxModel.java), [cấu hình ML](../backend/src/main/resources/application.yml), [ledger dự báo](../backend/src/main/resources/db/migration/V8__regime_prediction_ledger.sql).

## 9. Trợ lý AI và RAG hoạt động thế nào?

Copilot kết hợp dữ liệu danh mục/thị trường với các đoạn tài liệu tìm được. `KnowledgeService` chia tài liệu theo ký tự: độ dài tối đa 1100, bước 900, tức overlap tối đa 200 ký tự. Không gọi các con số này là token.

Khi cấu hình embedding endpoint, hệ thống có nhánh hybrid: full-text search và vector search rồi hợp nhất theo Reciprocal Rank Fusion, code dùng `1/(60+rank)`. Khi embedding URL trống, mode được công khai là `FULL_TEXT`; lỗi embedding có fallback full-text. Vì vậy không khẳng định vector retrieval luôn bật chỉ vì database có extension pgvector.

pgvector lưu/tìm vector trong PostgreSQL; bản thân extension không tự tạo embedding hay tự trả lời câu hỏi. Full-text hỗ trợ tìm theo từ, vector hỗ trợ độ gần ngữ nghĩa; RRF hợp nhất thứ hạng thay vì cộng trực tiếp các score khác thang đo.

Tài liệu có owner trong metadata; truy vấn giới hạn tài liệu công khai hoặc của user tương ứng. `CopilotService` có thể gọi Vertex AI bằng service account hoặc Gemini API bằng cấu hình, và có mode `DATA_ONLY` khi phù hợp. Không giả định API key đang tồn tại chỉ vì có code hỗ trợ.

RAG giúp cung cấp bằng chứng và nguồn, không bảo đảm LLM luôn đúng. Việc ghi nhận giao dịch vẫn phải đi qua API và kiểm tra nghiệp vụ; không thể lấy câu trả lời văn bản của LLM làm bằng chứng một transaction đã commit.

Bằng chứng: [KnowledgeService](../backend/src/main/java/com/equifolio/copilot/KnowledgeService.java), [CopilotService](../backend/src/main/java/com/equifolio/copilot/CopilotService.java), [AiUsageLimiter](../backend/src/main/java/com/equifolio/copilot/AiUsageLimiter.java), [migration search](../backend/src/main/resources/db/migration/V6__goals_and_knowledge_search.sql).

## 10. Đồng bộ dữ liệu và tác vụ nền

Backend có job đồng bộ thị trường lúc 14:50 theo `Asia/Ho_Chi_Minh`, cùng lần kiểm tra pending mỗi phút trong khung giờ được cấu hình trong code. Trigger không có nghĩa dữ liệu đã hoàn tất: job kiểm tra ngày dữ liệu thực tế và trạng thái lưu, ghi success/pending để retry. Có nhánh vàng và cổ phiếu riêng.

Embedded ONNX có lịch refresh 15:30 các ngày trong tuần và kiểm tra phiên dữ liệu đầu vào. Ngoài Spring scheduler, repo còn có systemd timer cho backup/monitor và một số tác vụ dữ liệu. Không đánh đồng tất cả scheduler với Spring Batch: hiện `pom.xml` không khai báo starter Spring Batch dù README cũ có nhắc tới.

`LiveQuoteCache` và dữ liệu đã tính trước có vai trò giảm truy vấn/call nguồn, nhưng tuổi dữ liệu phải được thể hiện. Không forward-fill rồi coi là phiên mới nếu nguồn đang chậm. Trường hợp provider lỗi cần trả unavailable/stale hoặc giữ bản thành công gần nhất có nhãn phù hợp, tùy contract của chức năng.

Bằng chứng: [DailyMarketSyncJob](../backend/src/main/java/com/equifolio/market/DailyMarketSyncJob.java), [DailyMarketSyncStore](../backend/src/main/java/com/equifolio/market/DailyMarketSyncStore.java), [LiveQuoteCache](../backend/src/main/java/com/equifolio/market/LiveQuoteCache.java), [ops README](../ops/README.md).

## 11. Docker, networking và lưu trữ

| Thành phần | Trong container | Publish trên host theo Compose | Vai trò |
|---|---|---|---|
| frontend/Nginx | 80 | 80:80 | Điểm vào giao diện và API proxy |
| backend | 8080 | Không publish trực tiếp | Xử lý API/nghiệp vụ |
| postgres | 5432 | 127.0.0.1:5432 | Database, chỉ bind loopback host |
| pgweb | 8081 theo image | 127.0.0.1:8081 | Công cụ quản trị DB, không publish mọi interface |
| migrate | Job một lần | Không có | Flyway và cấp quyền runtime |

`EXPOSE 8080` trong Dockerfile chỉ mô tả cổng ứng dụng; không tương đương `ports:` để publish ra host. Trong một container, `localhost` là chính container đó; backend dùng `DB_HOST=postgres`, không dùng localhost để tìm container PostgreSQL khác.

Backend cũng dùng multi-stage build: Maven/JDK build JAR, image runtime dùng JRE 21 và user riêng thay vì root. Dockerfile backend chạy `-DskipTests package`, nên không dùng việc image build thành công để khẳng định test đã chạy. Test cần được chạy ở bước khác trước triển khai.

Named volume `postgres_data` giữ dữ liệu database khi thay container; xóa volume vẫn có thể mất dữ liệu. Volume không thay thế backup. `restart: unless-stopped` là chính sách khởi động lại process/container, không chứng minh API và mọi nguồn dữ liệu đều healthy. `depends_on` cũng không tự xử lý mọi lỗi phụ thuộc phát sinh sau khi startup.

Bằng chứng: [Compose](../docker-compose.yml), [backend Dockerfile](../backend/Dockerfile), [frontend Dockerfile](../frontend/Dockerfile).

## 12. Vận hành, backup và quan sát lỗi

Repo có công cụ `ops/equifolio_ops.py`: tạo PostgreSQL dump, kiểm tra archive, restore thử vào container tạm không nối production database, và monitor trạng thái. Theo tài liệu ops, backup giữ 14 ngày và ít nhất hai bản hoàn tất mới nhất; có lịch backup, restore-check và health-check. Đây là workflow được mô tả trong repo; kiểm tra timer runtime trước khi khẳng định một máy cụ thể đang thực thi đầy đủ.

Tài liệu hiện ghi chưa cấu hình đích backup ngoài host. Backup tại cùng máy vẫn có nguy cơ mất cùng máy. Không khẳng định đã có offsite backup, replication, high availability hoặc email/Slack cảnh báo nếu chưa có bằng chứng cấu hình.

Lệnh đọc trạng thái thường dùng khi phỏng vấn/demo:

```bash
docker compose ps
docker compose logs --tail 100 frontend backend
systemctl --user list-timers 'equifolio-*' --all
```

Tránh đưa `.env`, JWT secret, API key hoặc database password vào màn hình demo/log chia sẻ. `/api/v1/health` là controller trong repo nhưng security hiện chỉ mở GET market/auth theo rule cụ thể; không tự giả định endpoint health đó truy cập ẩn danh hay đã kiểm tra đủ database/model.

### Quy trình tìm lỗi theo luồng request

| Hiện tượng | Bước kiểm tra đầu tiên | Điều cần phân biệt |
|---|---|---|
| 502 từ Nginx | backend còn chạy không, service DNS và cổng 8080 | Proxy không nhận upstream hợp lệ khác lỗi nghiệp vụ 400 |
| 504 | log request, DB, upstream ngoài, thời gian xử lý | Tăng timeout chỉ che triệu chứng nếu gốc là truy vấn chậm |
| 401 | cookie có được gửi không, token hết hạn/version bị thu hồi | Secure cookie trên HTTP, credential version sau logout |
| 403 | quyền tài nguyên và `CSRF_INVALID` | Không phải mọi 403 là hết phiên đăng nhập |
| 429 | giới hạn Nginx hay backend, `Retry-After` | Không retry liên tục làm tăng tải |
| Giao diện cũ | HTML cache, hash asset, container/image đang dùng | Asset immutable đúng cần HTML không bị giữ quá lâu |
| Giá hoặc dự báo cũ | ngày nguồn, sync run, model boundary/status | Không biến dữ liệu cũ thành phiên mới bằng sửa timestamp |
| Chậm khi tăng người dùng | query latency, Hikari, external calls, CPU inference | Đo nút thắt trước khi thêm replica hoặc tăng pool |

Bằng chứng: [ops README](../ops/README.md), [HealthController](../backend/src/main/java/com/equifolio/common/HealthController.java), [SecurityConfig](../backend/src/main/java/com/equifolio/auth/SecurityConfig.java).

## 13. Nếu nhà tuyển dụng hỏi về scale

Trước hết nói giới hạn đã biết: Compose hiện có một backend và một database, chưa có bằng chứng load test trong lần khảo sát này. Không tự nhận phục vụ hàng chục nghìn user đồng thời.

Hướng mở rộng hợp lý là đo p95/p99 và truy vấn chậm; tối ưu index, dữ liệu tính sẵn và timeout; sau đó mới cân nhắc nhiều backend sau upstream pool. Khi nhân replica, phải xét counter giới hạn request trong bộ nhớ, trạng thái/cache model, lịch job và số connection database cộng dồn. Session stateless không tự giải quyết các trạng thái đó.

Một số phần đã dùng khóa/claim trong database như stream dự báo, AI quota và prepared performance; các phần đó vẫn cần xem xét contention khi scale. `synchronized` chỉ khóa trong một JVM, không thay khóa liên process. Nếu cần counter toàn cụm thì mới xem xét một storage dùng chung; Redis là một hướng cải tiến, không phải thành phần đang được Compose này triển khai.

## 14. Những điều không nên nói quá so với bằng chứng

| Câu dễ nói sai | Cách trình bày đúng với repo |
|---|---|
| “Em làm microservices” | Backend chính là một monolith chia module; worker inference là tùy chọn |
| “Nginx đã cân bằng tải nhiều backend” | Đang proxy một backend; có thể cấu hình thêm upstream pool |
| “Nginx trong Docker tự lo HTTPS” | File hiện listen 80; phải xác minh TLS ngoài và origin |
| “JWT hoàn toàn không dùng database” | Filter vẫn đọc user và credential version |
| “HttpOnly chống hết XSS, có JWT thì bỏ CSRF” | HttpOnly hạn chế đọc cookie; cookie auth vẫn cần CSRF |
| “JPA tự bảo đảm không mất số dư” | Cần transaction, optimistic version, constraint và xử lý conflict |
| “Model tự học sau mỗi request” | Train offline, runtime load artifact và suy luận |
| “Điểm score 0,8 nghĩa là chắc 80%” | Contract score chưa mặc định là xác suất hiệu chỉnh |
| “Có pgvector nên lúc nào cũng semantic search” | Embedding URL trống thì FULL_TEXT |
| “README có Spring AI/Batch nên đang dùng” | POM hiện dùng HTTP client cho Gemini và scheduler riêng; kiểm tra dependency thực |
| “Container còn chạy nghĩa là hệ thống healthy” | Cần kiểm tra request, database, nguồn giá và model freshness |
| “Volume là backup” | Cần dump và kiểm tra restore độc lập |
| “Pro demo là đã thanh toán thật” | Repo ghi rõ billing simulator, không có payment provider thật |
| “CSV mới đã được model production sử dụng” | Đây là bộ nghiên cứu; chưa retrain/deploy từ bộ mới |

## 15. Bộ câu hỏi để tự luyện

1. **Vì sao dùng Nginx khi Spring Boot cũng phục vụ HTTP?** Nginx phục vụ static assets và làm điểm vào proxy, header/cache/rate limit; Spring Boot tập trung API nghiệp vụ.
2. **Nếu bỏ Nginx thì app có chạy được không?** Backend vẫn là HTTP server; nhưng phải thay cách phục vụ frontend, routing và các chính sách lớp ngoài. Nginx là lựa chọn triển khai, không phải thư viện bắt buộc của React.
3. **Request tới `/app/portfolio` refresh vì sao không 404?** Nginx có SPA fallback riêng ở `/app/`; router phía trình duyệt xử lý trang sau khi bundle tải.
4. **Nginx proxy tới localhost:8080 có đúng trong Compose không?** Không nếu backend ở container khác; dùng service `backend:8080`.
5. **Vì sao `/assets/` cache lâu còn HTML no-store?** Hash tên asset nhận diện phiên bản, còn HTML cần tham chiếu đúng bundle mới.
6. **Khác nhau giữa 401 và 403?** 401 là thiếu/xác thực không hợp lệ; 403 có thể do quyền hoặc CSRF, phải đọc mã lỗi cụ thể.
7. **Logout JWT vốn chưa hết hạn có tác dụng gì?** Credential version trong DB đổi làm token cũ không còn hợp lệ; cookie cũng được xóa.
8. **Hai lệnh cùng trừ một ví được bảo vệ thế nào?** Transaction và `Account.@Version` phát hiện cập nhật cạnh tranh; cần xử lý failure và không phát lại lệnh mù quáng.
9. **Vì sao không chỉ cộng số dư tài khoản để kiểm tra sổ cái?** Các tài khoản khác đơn vị; cần tiền quy đổi và cả phí/thuế, đối chiếu entries.
10. **Vì sao PostgreSQL thay vì chỉ một file JSON?** Dữ liệu quan hệ, transaction, constraint, concurrent access, truy vấn và phục hồi.
11. **Vì sao migration là job riêng?** Tách quyền thay schema khỏi quyền chạy web application và kiểm soát thứ tự rollout.
12. **Model sai hoặc dữ liệu cũ thì sao?** API có trạng thái unavailable/stale/refit; không bịa ra dự báo mới hay thay timestamp.
13. **ONNX giúp gì?** Đưa artifact train offline vào runtime Java; cần kiểm tra feature parity, metadata và quản lý tài nguyên native.
14. **RAG khác fine-tune?** RAG lấy thông tin liên quan lúc hỏi, không phải cập nhật trọng số LLM mỗi khi thêm tài liệu.
15. **RRF giải quyết gì?** Kết hợp thứ hạng lexical và semantic khi score gốc khác thang đo.
16. **Cache và tính sẵn khác nguồn dữ liệu chuẩn thế nào?** Phải có version, thời điểm cập nhật và cơ chế invalidation; không được làm mất lineage của dữ liệu gốc.
17. **Backup có tốt không nếu chưa restore thử?** Chưa đủ bằng chứng phục hồi; repo có bước restore-check vào môi trường tạm.
18. **Nếu tăng backend từ 1 lên 3?** Xét load balancing, tổng DB pool, scheduler, limiter và trạng thái model; không chỉ sửa replicas.
19. **Có gửi lệnh mua bán thật ra sàn không?** Những luồng được khảo sát ghi nhận/mô phỏng danh mục trong ứng dụng; không có bằng chứng broker execution integration ở các luồng này.
20. **Bài học về dữ liệu ML trong dự án?** Phải phân biệt giá, vốn hóa và trọng số; dùng đúng ngày, đúng sàn, biết lịch thành phần và tránh dùng dữ liệu tương lai.

## 16. Kịch bản ôn trước buổi phỏng vấn

Trong 10 phút đầu, tự vẽ lại sơ đồ browser → Nginx → backend → PostgreSQL và giải thích mỗi mũi tên. Sau đó mở `nginx.conf`, chỉ được ba location: `/assets/`, `/app/`, `/api/` và nói cache/routing khác nhau.

Trong 15 phút tiếp theo, lần theo login → cookie → JWT filter → user/version → logout. Tiếp tục lần theo một giao dịch mua và giải thích transaction, BigDecimal, `@Version`, entries/monetaryValue. Không chỉ đọc tên annotation; hãy mô tả một tình huống lỗi mà annotation giải quyết.

Trong 15 phút cuối, trình bày một trade-off: monolith dễ triển khai nhưng chưa phải nhiều service độc lập; ONNX giảm phụ thuộc Python runtime nhưng phải bảo đảm feature parity; dữ liệu tính sẵn nhanh hơn nhưng cần freshness/version; RAG có nguồn nhưng vẫn cần kiểm soát câu trả lời. Kết thúc bằng cách chẩn đoán một lỗi 502 và một lỗi 403.

## 17. Phạm vi xác minh của báo cáo

Đã đọc các file cấu hình, source và tài liệu vận hành được liên kết. GitNexus query được thử nhưng công cụ báo không tạo được full-text index trong database chỉ đọc và không trả kết quả; phần mô tả được đối chiếu trực tiếp với code. Không thay đổi code nghiệp vụ hoặc triển khai dịch vụ khi lập báo cáo này.

Không chạy lại toàn bộ test Java/frontend, không load test và không kiểm tra quyền cấu hình Cloudflare thực tế trong tác vụ báo cáo. Các kết quả test dữ liệu thị trường nằm trong báo cáo phương pháp riêng. Vì vậy phân biệt rõ: “có implementation trong repo”, “đã được test ở lần này” và “đang được bật trên production” là ba mức bằng chứng khác nhau.
