# Free/Pro, vai trò và ba model dự báo từng mã — 26/10/2026

## Phạm vi

Mở ba model **Logistic, CatBoost, RBF xấp xỉ** dự báo xu hướng từng mã sau 20 phiên cho Pro và Admin. VNINDEX không thuộc thay đổi này. Dùng dữ liệu và model đã huấn luyện của dự án; lần triển khai này chỉ xuất ONNX và tích hợp, không huấn luyện lại.

**Toàn bộ nâng cấp/gia hạn chỉ giả lập.** Không tích hợp cổng thanh toán, khóa thanh toán, webhook, thông tin thẻ, chuyển khoản hay giao dịch tiền thật. Không ghi nghiệp vụ vào danh mục, sổ tiền hoặc lịch sử mua bán cổ phiếu. Giao diện luôn hiển thị nhãn giả lập; không có giá tiền hay mã QR thanh toán.

## Phân quyền

| Tài khoản | Tính năng hiện có | Ba model từng mã | Quản lý tài khoản |
|---|---|---|---|
| Chưa đăng nhập | Theo quyền sẵn có | Không | Không |
| USER + FREE | Có | Không | Không |
| USER + PRO còn hạn | Có | Có | Không |
| ADMIN, bất kể gói | Có | Có | Có |

Role và plan độc lập. Tên đăng nhập `admin` không tự cấp quyền. Đăng ký mới luôn USER/FREE; payload tự gửi role/plan không cấp đặc quyền. Principal lấy vai trò từ DB khi xác thực từng request, không tin vai trò do client/token tự khai; thu hồi quyền có hiệu lực với request tiếp theo. Backend kiểm tra quyền trước khi suy luận, không chỉ ẩn nút trên UI. Admin không được tự hạ vai trò.

## Code và luồng xử lý

- `backend/src/main/resources/db/migration/V17__roles_and_demo_subscriptions.sql`: thêm `users.app_role`, bảng `subscriptions`, `demo_billing_events`, ràng buộc enum và khóa ngoại. Không sửa dữ liệu tài chính.
- `profile/User.java`, `auth/UserPrincipal.java`, `adminforecast/AdminForecastAccess.java`: lưu role, tạo authority ROLE_USER/ROLE_ADMIN và chuyển cổng dự báo admin cũ sang quyền lưu trong DB.
- `subscription/SubscriptionService.java`: nguồn quyết định gói/quyền, nâng cấp, hủy/tự gia hạn, mô phỏng hết kỳ, quản trị.
- `subscription/SubscriptionLifecycle.java`: bootstrap tài khoản admin cũ theo ID cấu hình và lịch kiểm tra gia hạn mỗi 60 giây.
- `subscription/SubscriptionController.java`: API subscription và admin.
- `forecast/ProStockForecastService.java`: tải bundle ONNX, kiểm hash, kiểm snapshot, chạy Logistic/CatBoost/RBF.
- `forecast/ForecastCircuitBreaker.java`: circuit breaker riêng từng model.
- `forecast/ProStockForecastController.java`, `forecast/ForecastAccessAdvice.java`: chặn quyền, trả đúng 4xx/503, `Cache-Control: no-store`, `Retry-After`.
- `frontend/src/components/market/ProStockForecast.tsx`: chọn một/cả ba model, kết quả từng model và lỗi độc lập; modal gói giả lập, quản trị tài khoản. `MarketTab` hiển thị component mới.
- `frontend/src/services/subscription.ts`: request có CSRF, cookie cùng origin, Idempotency-Key. AuthContext/Header hiển thị vai trò từ server.

Luồng dự báo: cookie xác thực → principal từ DB → kiểm Pro/Admin và hạn gói → kiểm model/mã/snapshot → circuit breaker của model → ONNX → điểm tăng, ngày dữ liệu và đánh giá lịch sử.

## API

Prefix `/api/v1`; yêu cầu đăng nhập, request ghi cần CSRF.

| Method | Endpoint | Nội dung |
|---|---|---|
| GET | `/subscription` | Role, plan, hạn, autoRenew, trạng thái, cờ demo |
| POST | `/subscription/demo/checkout` | `{ "success": true/false }`, UUID `Idempotency-Key` bắt buộc |
| PUT | `/subscription/demo/settings` | `{ "autoRenew": boolean, "cardOk": boolean }` — `cardOk` chỉ là kết quả mô phỏng, không phải thẻ |
| POST | `/subscription/demo/renew` | Kết thúc kỳ giả lập ngay; UUID `Idempotency-Key` bắt buộc |
| GET | `/stock-forecasts/models` | Danh sách model, khả dụng, ngày snapshot |
| GET | `/stock-forecasts/{logistic,catboost,rbf}?ticker=FPT` | Pro/Admin; dự báo T+20 |
| GET | `/admin/users?query=...` | Admin; tìm username/email, tối đa 50 |
| PUT | `/admin/users/{id}/access` | Admin; `{ "role": "USER"/"ADMIN", "pro": boolean }` |

401 chưa đăng nhập, 403 thiếu quyền, 409 xung đột key/tự hạ quyền, 422 dữ liệu/model không hợp lệ, 503 inference không sẵn sàng. Các response quyền/gói không cache. Cờ `BILLING_DEMO_ENABLED=false` mặc định: các thao tác demo bị chặn. Đặt true chỉ mở mô phỏng; không tồn tại chế độ thanh toán thật.

## Idempotency và gia hạn

Checkout khóa hàng user `FOR UPDATE` trong transaction; event có khóa chính `(user_id, request_id)`. Cùng user/key và outcome chỉ thực hiện một lần, kể cả hai request đồng thời; gửi cùng key nhưng đổi outcome trả 409. Khác user dùng cùng UUID không xung đột. Retry trả trạng thái hiện tại, không cam kết phát lại nguyên response cũ.

Checkout thành công cộng 30 ngày từ `max(now, paidThrough)` và bật tự gia hạn giả lập. Thất bại không cấp Pro. Hủy tự gia hạn giữ quyền đến hết kỳ. Bật lại khi còn hạn khôi phục ACTIVE để scheduler xử lý đúng. Scheduler khóa hàng đến hạn bằng `FOR UPDATE SKIP LOCKED`; event theo kỳ cũ chống xử lý hai lần. Thành công mở thêm kỳ 30 ngày từ thời điểm xử lý; thất bại chuyển PAST_DUE, hết quyền và không tự thử vô hạn. Nút mô phỏng đến kỳ làm hết kỳ ngay và dùng cùng xử lý gia hạn, được chống trùng bằng key riêng.

Frontend ngăn thao tác đồng thời và giữ key trong bộ nhớ để retry khi chưa biết kết quả. Key không được lưu qua tải lại trang; client tích hợp API cần lưu key của nghiệp vụ đang chờ và dùng lại khi retry. PUT settings/PUT access có tính đặt trạng thái; cấp Pro lặp lại khi đang còn hạn không cộng thêm ngày.

## Circuit breaker

Riêng từng model: 3 lỗi suy luận liên tiếp → OPEN 30 giây → HALF_OPEN cho đúng một request thử → thành công CLOSED, lỗi OPEN lại. Lỗi dữ liệu 4xx không tính là lỗi hệ thống. Generation counter ngăn completion cũ của request đồng thời ghi đè trạng thái mới. OPEN/HALF_OPEN bận trả 503 với `Retry-After: 30`. Không dùng breaker để che lỗi phân quyền hay tự chuyển sang model khác. Trạng thái breaker ở RAM từng instance, reset khi restart; không phải breaker phân tán.

## Dữ liệu, model và giới hạn

Bundle ở `backend/src/main/resources/stock-forecast-pro/`: `contract.json`, `inputs.json`, `catboost.onnx`, `rbf.onnx`, `parity.json`. Contract ghi SHA-256, phiên bản, 32 feature, horizon, giai đoạn kiểm định. ONNX Runtime dùng một inference thread mỗi session.

`ml/export_pro_forecast_bundle_20261026.py` xuất từ artifact đã có. CatBoost bỏ ZipMap để trả tensor; RBF xuất đúng chuỗi scaler → Nystroem RBF → Logistic. So 1.000 probe với Python: CatBoost sai số tối đa 0; RBF khoảng 2,98e-7. Java được kiểm tra cả 30 mã × 2 model với golden scores.

CatBoost/RBF hiện sử dụng **snapshot 23/10/2026, 30 mã**, không lấy feature mới theo từng request. Backend từ chối snapshot quá 7 ngày hoặc tương lai. **Chưa có tác vụ tự cập nhật snapshot hằng ngày**: muốn duy trì sử dụng phải tạo snapshot/bundle mới từ dữ liệu nội bộ, kiểm parity và triển khai lại. Exporter này gắn với dữ liệu ngày 23/10/2026; cần cập nhật đầu vào/ngày khi dùng cho kỳ sau. Logistic tiếp tục dùng pipeline dữ liệu đóng cửa hiện có nên ngày dữ liệu có thể khác.

CatBoost accuracy lịch sử khoảng 53,93%; RBF khoảng 54,61%, trên cohort/giai đoạn kiểm định khác nhau. Không coi đây là mức đúng tương lai hay tuyên bố đạt 7x% như bài báo. Điểm tăng chưa hiệu chuẩn; ngưỡng >=0,55 nghiêng tăng, <=0,45 nghiêng giảm, ở giữa chưa rõ. Giao diện hiển thị ngày dữ liệu, đối chứng và đánh giá lịch sử, không gọi điểm là độ chắc chắn.

## Kiểm thử và tác động

GitNexus đã phân tích trước khi sửa các symbol hiện hữu. `User` có rủi ro CRITICAL (27 phụ thuộc trực tiếp, 14 flow), đã cảnh báo và kiểm tra hồi quy auth/profile; UserPrincipal, MarketTab, AuthProvider, Header và cổng dự báo admin có phạm vi LOW. Không commit toàn bộ working tree vì có các thay đổi nghiên cứu/giao diện từ trước.

- Full backend: 169 test, 0 lỗi, 8 skipped ở lượt đầy đủ; sau bổ sung test bật lại gia hạn, lượt targeted 27 test đều pass và package thành công.
- Frontend: build thành công; 14 UI test và 5 security test pass.
- PostgreSQL thật trên container dùng một lần: checkout đồng thời/key lặp, đổi payload 409, hết hạn, hủy/bật lại gia hạn, scheduler, thất bại, role độc lập plan, không tự nâng quyền. Test phá dữ liệu chỉ chấp nhận URL DB thử nghiệm cố định.
- Circuit breaker: ngưỡng, hồi phục, loại trừ 4xx và chỉ một probe đồng thời.
- ONNX Java: 60 điểm khớp Python; snapshot cũ bị chặn.
- Browser end-to-end và trạng thái triển khai: xem phần ghi nhận cuối báo cáo sau khi hoàn tất.

## Vận hành và rollback

Migration V17 cộng thêm schema; không xóa cột/bảng hiện có. Bootstrap chỉ cấp ADMIN nếu `ADMIN_FORECAST_USER_ID` trỏ đúng user tên `admin` và DB chưa có ADMIN. Không dùng tên admin đơn thuần để suy quyền. Cài đặt mới phải cấu hình ID đã xác minh; không mặc định cấp user đầu tiên.

Trước rollout cần backup PostgreSQL, giữ image cũ và các biến runtime hiện hữu, bật duy nhất mô phỏng bằng `BILLING_DEMO_ENABLED=true`. Rollback bằng image backend/frontend cũ, giữ schema cộng thêm; không hạ migration hoặc xóa dữ liệu người dùng. Không ghi bí mật vào báo cáo hay file override được theo dõi Git.

Tài nguyên: tái sử dụng môi trường/test tool sẵn có, không tải dữ liệu hay train thêm. Đã dọn cache npm tạm do phiên này tạo khi đĩa gần đầy; giữ nguyên dữ liệu và artifact nghiên cứu. Filesystem tại thời điểm kiểm tra vẫn 33 GB, khoảng 767 MB trống; chưa thấy dung lượng mở rộng 10 GB được phản ánh.

## Ghi nhận nghiệm thu

Browser trên bản sao DB/cổng loopback 18085 đã pass: anonymous/Free bị chặn, nâng cấp UI, cả ba model FPT chạy thật, mobile 390 px, request checkout đồng thời cùng key chỉ thêm một kỳ, payload khác bị 409, hủy và mô phỏng hết kỳ thu hồi Pro, gia hạn thất bại về Free, quản trị UI cấp/thu hồi quyền có hiệu lực ngay. Không có lỗi JS chưa bắt hoặc request tới các cổng thanh toán được giám sát. Kết hợp kiểm tra source xác nhận không có tích hợp thanh toán thật. Số dư/số bản ghi ledger đối chiếu giữa các lượt trước không đổi.

Artifact kiểm thử phiên làm việc: `/tmp/equifolio-pro-browser-result.json`, `/tmp/equifolio-pro-visual/`, `/tmp/equifolio-pro-tests-final.log`, `/tmp/equifolio-pro-regression.log`, `/tmp/equifolio-pro-frontend-checks.log`. Đây là file tạm; báo cáo này ghi lại kết quả bền vững.

Có override không chứa bí mật `docker-compose.pro-demo.yml` để bật demo trong các lần build tiếp theo. Cần giữ cấu hình bootstrap admin đã xác minh ở môi trường triển khai. Không thêm flag nào để chuyển sang tiền thật.

Rollout hoàn tất lúc khoảng 16:01 (Asia/Ho_Chi_Minh), 26/10/2026. Image đã kiểm thử được dùng cho backend/frontend đang chạy; giữ các biến runtime cũ và bật `BILLING_DEMO_ENABLED=true`. Flyway V17 thành công; account id 4/username admin đã bootstrap thành ADMIN. Live smoke: frontend 200, CSRF 200, dự báo anonymous 401; chưa tạo subscription/event giả trên DB thật (event count 0 lúc xác minh). Backup DB trước V17 và private override runtime ở `~/.local/state/equifolio-pro-rollout/` (chỉ chủ tài khoản được đọc); image rollback `equifolio-pro-backend-before:20261026` và `equifolio-pro-frontend-before:20261026`. Không lưu bí mật vào Git.

Sau khi thêm guard DB, chạy lại 9 PostgreSQL test: 0 lỗi, 0 skipped. Browser pass toàn bộ như trên. Đối chiếu ledger ở lượt kiểm tra trước đã khớp; truy vấn đối chiếu bổ sung sau lượt browser cuối không thực hiện được vì dùng sai tên cột, nên không có kết luận đối chiếu ledger riêng cho lượt cuối. Các container preview và PostgreSQL test được dừng/xóa sau nghiệm thu để tiết kiệm tài nguyên; giữ source test, log, screenshot và model.
