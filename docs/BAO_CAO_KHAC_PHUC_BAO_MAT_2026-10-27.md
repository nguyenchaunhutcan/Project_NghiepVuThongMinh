# Khắc phục bảo mật và giữ Pro giả lập — 27/10/2026

Đã cập nhật source, kiểm thử và triển khai backend/frontend lên web hiện tại. Báo cáo tiếp nối `RA_SOAT_BAO_MAT_2026-10-27.md`, `SECURITY_FIX_REPORT_2026-10-23.md` và `BAO_CAO_CAI_THIEN_BAO_MAT_2026-10-25.md`.

## 1. Kết quả theo từng điểm rà soát

| Điểm trước bản vá | Kết quả hiện tại |
|---|---|
| Backend dùng PostgreSQL superuser | Backend dùng `equifolio_app`, chỉ có quyền đọc/ghi bảng và sử dụng sequence; không có superuser, tạo role/database hoặc bypass RLS. Không được tạo/sửa bảng, chuyển sang postgres hay đọc bảng Flyway. |
| Web giữ credential migration | Bỏ `env_file` tổng quát khỏi backend. Compose truyền allowlist biến; mật khẩu DB runtime riêng. Tác vụ `migrate` chạy riêng trước backend, web tắt Flyway và không nhận mật khẩu DB quản trị. |
| Pro giả lập bị coi là rủi ro khi thu phí thật | Theo yêu cầu chủ dự án, **tiếp tục bật giả lập**, không tích hợp thanh toán thật. User bấm “Nâng cấp Pro (giả lập)” một lần → giả lập thành công → cấp 30 ngày Pro và bật tự gia hạn giả lập. Giao diện ghi rõ không thu tiền/nhập thẻ. |
| Quote công khai gọi nguồn ngoài mỗi request | Cache thành công 30 giây, kết quả rỗng 5 giây; tối đa 256 mã; gộp request cùng mã; tối đa 4 cuộc gọi nguồn ngoài đồng thời. Validate ticker trước khi gọi mạng. |
| Thiếu giới hạn quote ở nginx | 5 request/giây mỗi địa chỉ kết nối, burst 10; tổng 20/giây, burst 20; tối đa 8 kết nối quote mỗi địa chỉ; vượt hạn mức trả 429. Giới hạn body 1 MiB. |
| Logout không thu hồi token sao chép | Logout cập nhật nguyên tử `credentialVersion` và `rowVersion`; **mọi JWT cũ của tài khoản mất hiệu lực**, kể cả cookie bị sao chép. Đăng nhập mới vẫn hoạt động. |
| JWT còn trả trong JSON | `AuthResponse.token` bị loại khỏi JSON; server vẫn dùng giá trị này để đặt cookie HttpOnly. Frontend không yêu cầu trường token nữa. |
| Thiếu header trình duyệt | Đã thêm CSP, frame-ancestors none, X-Frame-Options DENY, nosniff, Referrer-Policy, Permissions-Policy. HSTS một năm cho domain chính; không ép localhost, không tự áp includeSubDomains/preload. |
| Inline script khởi tạo theme | Chuyển sang `/theme.js`, cho phép CSP `script-src 'self'` không cần unsafe-inline cho script. Inline style vẫn được phép để biểu đồ/React hiện có hoạt động. |
| Token VNAppMob fallback trong cấu hình | Bỏ token khỏi application.yml. Runtime không cấu hình key này và không sử dụng fallback; nguồn vàng mặc định vẫn là vang.today. **Không có quyền truy cập tài khoản nhà cung cấp để xác nhận/thu hồi token cũ phía họ.** Không tuyên bố token đã được thu hồi; nếu đó là key riêng còn hiệu lực, chủ tài khoản cần revoke tại nhà cung cấp. |

Pro vẫn là gói tính năng riêng, không phải vai trò admin. Giữ kiểm tra quyền server và UUID Idempotency-Key: gửi lại cùng mã không cộng thời hạn lần nữa. Các chức năng quản lý/gia hạn giả lập vẫn có. Không thêm cổng thanh toán hay gọi nhà cung cấp thanh toán thật.

### Giới hạn vận hành quote

Nginx tính IP theo địa chỉ kết nối thực, không tin header IP do client tự gửi. Nếu mọi người đi qua một reverse proxy/tunnel, họ có thể chia sẻ một hạn mức. Cần cấu hình real-IP với danh sách proxy đáng tin nếu muốn tách từng người dùng phía sau proxy; không được tùy tiện tin X-Forwarded-For công khai. Cache và giới hạn đồng thời nằm ở một backend; khi scale nhiều instance cần thiết kế quota chung.

## 2. Dependency và các cảnh báo còn trong scanner

Đã cập nhật:

- Spring Boot 3.3.4 → 3.5.16.
- Google Auth 1.24.1 → 1.54.0.
- Jackson BOM 2.21.8, Log4j 2.26.1, Tomcat 10.1.61, PostgreSQL JDBC 42.7.14; các override này mới hơn BOM mặc định và được kiểm thử cùng ứng dụng.
- Vite 8.3.5 và plugin React 6.1.2; cập nhật package-lock.

`npm audit`: **0 cảnh báo**. OSV được truy vấn cho **99 artifact Maven runtime** theo dependency:list, gồm dependency bắc cầu. Scanner còn hai advisory của Spring MVC 6.2.19; không ghi chúng thành “đã vá”:

| Advisory | Đánh giá với web hiện tại |
|---|---|
| [CVE-2026-47890](https://spring.io/security/cve-2026-47890/) | Chỉ ảnh hưởng SSE có view fragments. Source hiện không có SseEmitter/FragmentsRendering hoặc luồng render fragments qua SSE. |
| [CVE-2026-47884](https://spring.io/security/cve-2026-47884/) | Cần XsltView và implicit wildcard view rendering. Source hiện dùng REST JSON, không cấu hình XsltView/XSLT resolver hoặc đường render tương ứng. |

Đây là kết luận **không có đường thực thi tính năng bị ảnh hưởng trong ứng dụng hiện tại**, không phải bản vá thư viện. Theo advisory chính thức, bản vá nhánh 6.2.20 cần Enterprise; hướng OSS thay thế là nâng nền tảng lên Spring 7/Boot 4 trong đợt migration riêng. Phải đánh giá lại hai advisory khi thêm view rendering hoặc SSE. Không nâng major toàn nền tảng chỉ để làm scanner im lặng.

Kết quả và căn cứ được lưu trong [audit backend](security/backend-dependency-audit-2026-10-27.json) và [audit frontend](security/frontend-dependency-audit-2026-10-27.json). Audit dependency Maven/npm không bao phủ toàn bộ package hệ điều hành hay mã native bên trong ONNX Runtime.

## 3. Kiểm thử

| Kiểm tra | Kết quả |
|---|---|
| Maven toàn bộ suite mặc định | 172 qua, 0 lỗi; 17 test tích hợp opt-in không được bật |
| Frontend security / CSRF / UI | 5 / 3 / 31 qua; 0 lỗi |
| Build backend và frontend | Qua |
| Khôi phục dump vào database cô lập | Qua |
| Migration trên database mới | 20 migration qua |
| Quyền role DB trong bản sao | Đọc/ghi được; DDL, Flyway history và SET ROLE postgres bị từ chối |
| Chromium với API thật và bản sao DB | Đăng ký/đăng nhập, một lần bấm Pro, idempotency, Pro không có quyền admin, logout thu hồi cookie sao chép, CSRF, CSP và mobile qua |
| Ba endpoint dự báo thực | Logistic, CatBoost, RBF cho FPT đều qua trên bản sao DB |
| Quote burst | Ticker sai bị chặn trước mạng; burst trả 400/429 như dự kiến |

Lần chạy Maven đầu có một timeout vì image test chưa có Python. Sau khi chuẩn bị image Maven có Python, chạy lại toàn suite đạt kết quả trên; không sửa logic model để né bài test. Trình duyệt dùng thư viện hệ thống có sẵn trong thư mục công cụ riêng, không cài thêm dependency runtime cho web.

Bằng chứng: [tổng hợp test](security/test-summary-2026-10-27.json), [test DB](security/database-role-tests-2026-10-27.json), [test trình duyệt](security/browser-hardening-2026-10-27.json), [test dự báo](security/forecast-smoke-2026-10-27.json).

## 4. Triển khai và bảo toàn dữ liệu

- Đã triển khai image `equifolio-backend:security-20261027` và `equifolio-frontend:security-20261027`.
- Migration job kết thúc thành công trước khi khởi động backend; đã kiểm tra kết nối thật trong PostgreSQL bằng role `equifolio_app`.
- HTTPS domain chính trả 200 và đủ header CSP/HSTS/chống nhúng; API market và cấp CSRF trả 200. Cookie CSRF public có Secure, HttpOnly và tiền tố __Host-.
- JWT secret được giữ nguyên. Chỉ thêm mật khẩu runtime DB riêng; không in secret vào chat/docs. `.env` giữ quyền 0600.
- Giữ nguyên **5 user, 543 transaction và 1.649 entry** so với trước triển khai. Không tạo tài khoản thử hay giao dịch tài chính trên DB chính.
- **42 file model/optimizer được theo dõi có hash không đổi**. Hash JAR đang chạy khớp JAR đã kiểm thử; tài nguyên model trong JAR khớp source được bảo vệ.
- Các job đồng bộ thị trường hiện có tiếp tục chạy bằng quyền runtime; đây không phải dữ liệu giao dịch cá nhân. Không đổi lịch train/dự báo.
- Giữ PostgreSQL/pgweb chỉ bind localhost, backend không publish cổng host.

Môi trường kiểm tra riêng cùng các volume chứa bản sao dữ liệu đã được dọn sau khi hoàn tất.

Bằng chứng sau triển khai: [postdeploy](security/postdeploy-2026-10-27.json).

Backup dump PostgreSQL, cấu hình riêng và tag image quay lui được giữ ngoài repo tại `~/.local/state/equifolio/backups/security-20261027/` (thư mục 0700, file bí mật 0600). Dump đã được khôi phục thành công trên môi trường kiểm tra. Dọn cache build và một số image build trung gian không dùng để đủ dung lượng; giữ container dữ liệu và image quay lui của web hiện tại.

## 5. Cách triển khai tiếp và quay lui

`.env` cần `DB_PASSWORD` cho PostgreSQL/migration, `DB_APP_PASSWORD` riêng cho ứng dụng, `JWT_SECRET` và các credential dịch vụ đang dùng. Không dùng lại cùng mật khẩu cho hai role.

```bash
docker compose build backend frontend
docker compose up -d backend frontend
```

Compose sẽ chạy `migrate` với credential riêng trước backend. Không bật lại Flyway bằng credential superuser trong container web.

Nếu cần quay lui image, dùng cấu hình riêng đã lưu; không khôi phục dump đè lên dữ liệu mới chỉ vì cần quay lui code:

```bash
rollback_dir="$HOME/.local/state/equifolio/backups/security-20261027"
docker compose -p ct250h_nienluanchuyennganh \
  --env-file "$rollback_dir/.env" \
  -f "$rollback_dir/docker-compose.before.yml" \
  up -d --no-deps backend frontend
```

Quay lui về image cũ cũng khôi phục các điểm yếu ứng dụng cũ, nên chỉ dùng khi xử lý sự cố rồi triển khai bản sửa tiếp theo. HSTS đã được trình duyệt ghi nhận vẫn tồn tại đến hạn hoặc được cập nhật qua HTTPS.

Chưa commit/push. Đây là khắc phục các điểm đã xác định, không phải chứng nhận an toàn tuyệt đối hoặc kiểm thử xâm nhập toàn diện.
