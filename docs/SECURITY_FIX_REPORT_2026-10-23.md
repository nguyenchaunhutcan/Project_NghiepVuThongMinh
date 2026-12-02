# Báo cáo vá sáu lỗi bảo mật — 23/10/2026

Bản vá đã được thực hiện trong source, **chưa deploy production**. Báo cáo đối chiếu code trước bản vá tại commit `8ca117f4ca4abbd1efdda20d08697375724cbcda` với code sau bản vá trong workspace. Các đoạn code bên dưới được trích từ hai phiên bản đó; đoạn ngắn có thể chỉ là phần liên quan trong một hàm.

Phạm vi theo lựa chọn của chủ dự án: chỉ tác vụ server được ghi dữ liệu thị trường; Copilot chỉ sử dụng credential server. Không thêm hệ thống admin, không sửa dữ liệu tài chính thật, không đổi credential, không nâng dependency production, không commit/push hoặc deploy.

## 1. Đọc nhanh: sáu lỗi đã thay đổi thế nào?

| Lỗi | Code cũ cho phép gì? | Code mới chặn bằng gì? | Bằng chứng kiểm thử |
|---|---|---|---|
| Đăng nhập demo | Chấp nhận hai mật khẩu cố định dù BCrypt báo sai; còn ghi lại hash | Chỉ chấp nhận kết quả so khớp BCrypt | `AuthLoginSecurityTest`: 6 case |
| Sổ tiết kiệm | Đổi tái tục/tất toán sổ theo ID mà không xét chủ sở hữu | Truy vấn cả deposit ID và user ID từ phiên đăng nhập | `LedgerOwnershipSecurityTest`, `SecurityRoutesTest`, `LedgerSettlementTest` |
| Bút toán | User đã đăng nhập có thể đọc giao dịch của người khác bằng ID | Kiểm tra giao dịch thuộc user trước khi lấy entries | `LedgerOwnershipSecurityTest`, `SecurityRoutesTest` |
| API ghi market | Khách chưa đăng nhập cũng có thể yêu cầu sync/tạo mã chung | Chặn HTTP ghi tại filter; gỡ handler và caller frontend; giữ scheduled job | `SecurityRoutesTest`, `MarketReadIsolationTest`, các test sync hiện có |
| Giá thị trường chung | Giá giao dịch do user nhập ghi đè giá dùng chung | Giữ giá trong giao dịch riêng, không gọi hàm cập nhật quote chung | `LedgerPostingTest.tradePriceRemainsPrivateAndCannotCreateGlobalAssets` |
| API key Copilot | Một singleton giữ key do user sửa; key đó dùng cho các user tiếp theo | Xóa trạng thái/key endpoint; chỉ credential cấu hình server; từ chối key trong chat | `CopilotServiceTest`, `SecurityRoutesTest`, frontend `test:security` |

**Đăng nhập chỉ trả lời “mày là ai”; phân quyền còn phải trả lời “mày được truy cập đối tượng nào”.** Lỗi thứ 2 và 3 là thiếu bước thứ hai, thường gọi là IDOR/BOLA.

Không có kết luận rằng bot trong ảnh đã khai thác sáu lỗi này. Bản vá source cũng chưa làm container production tự thay đổi.

## 2. Đăng nhập demo: vì sao mật khẩu sai vẫn vào được?

File `AuthService.java`, hàm `login`. Code cũ kiểm tra BCrypt đúng, nhưng ngay sau đó có ngoại lệ theo username **hoặc** email:

```java
boolean matches = passwordEncoder.matches(req.password(), user.getPasswordHash());

// Hỗ trợ đăng nhập nhanh cho Demo User 'alex_nguyen' với mật khẩu '123456' hoặc 'password123'
if (!matches && ("alex_nguyen".equals(user.getUsername()) || "alex.nguyen@equifolio.vn".equalsIgnoreCase(user.getEmail()))) {
    if ("123456".equals(req.password()) || "password123".equals(req.password())) {
        matches = true;
        user.setPasswordHash(passwordEncoder.encode(req.password()));
        userRepository.save(user);
    }
}
```

Giả sử hash thật của tài khoản demo tương ứng mật khẩu khác. BCrypt trả `false`; nhánh đặc biệt lại gán `matches = true` khi nhận một trong hai chuỗi cố định, rồi lưu hash của chuỗi đó vào DB. Vì vậy chỉ đổi mật khẩu tài khoản không loại bỏ được đường bỏ qua này.

**Code mới:**

```java
boolean matches = passwordEncoder.matches(req.password(), user.getPasswordHash());

if (!matches) {
    throw new BadCredentialsException("Tên đăng nhập hoặc mật khẩu không chính xác");
}

String token = tokenProvider.generateToken(user.getId(), user.getUsername());
```

Không còn ngoại lệ theo tên/email. Nếu BCrypt không khớp, hàm dừng trước khi phát JWT và không ghi hash. `GlobalExceptionHandler` ánh xạ `BadCredentialsException` thành HTTP `401`, tránh để nó rơi vào nhánh lỗi hệ thống `500`.

Test thử hai mật khẩu cũ bằng cả username demo và email demo, thêm tài khoản thường và trường hợp mật khẩu đúng. Các case sai đều kiểm tra hash không đổi, không gọi `save`, không phát token.

**Giới hạn:** nếu hash hiện tại vốn khớp `123456`, đó vẫn là mật khẩu đúng sau bản vá. Muốn thay mật khẩu yếu hoặc thu hồi JWT đã cấp cần thao tác riêng; lượt này không tự làm trên tài khoản thật.

Đọc file: [AuthService.java](../backend/src/main/java/com/equifolio/auth/AuthService.java).

## 3. Sổ tiết kiệm: biết ID không đồng nghĩa được tất toán

File `LedgerService.java`, các hàm `toggleAutoRollover` và `settleSavingsDeposit`. Code cũ chỉ tìm ID:

```java
public SavingsDepositDTO toggleAutoRollover(Long depositId, Boolean autoRollover) {
    SavingsDeposit deposit = savingsDepositRepository.findById(depositId)
            .orElseThrow(() -> new IllegalArgumentException("Không tìm thấy sổ tiết kiệm ID: " + depositId));
```

```java
public TransactionDTO settleSavingsDeposit(Long depositId) {
    SavingsDeposit deposit = savingsDepositRepository.findById(depositId)
            .orElseThrow(() -> new IllegalArgumentException("Không tìm thấy sổ tiết kiệm ID: " + depositId));
```

Ví dụ A đã đăng nhập, B sở hữu sổ `20`. A gửi request tất toán ID `20`. Code cũ tải sổ của B rồi thực hiện vì không so với danh tính A. Tiền vẫn về ví B, nhưng A đã thay đổi sổ và có thể khiến B bị tính lãi rút trước hạn. Đây không phải bằng chứng A chuyển được tiền sang ví A.

**Code mới ở controller:** user ID được đọc từ principal của phiên xác thực; client không được tự chỉ định owner.

```java
public ResponseEntity<ApiResponse<TransactionDTO>> settleSavingsDeposit(@PathVariable("id") Long id) {
    TransactionDTO dto = ledgerService.settleSavingsDeposit(SecurityUtils.requireCurrentUserId(), id);
    return ResponseEntity.ok(ApiResponse.success("Tất toán sổ tiết kiệm thành công, tiền gốc và lãi đã chuyển về ví VND", dto));
}
```

**Code mới ở service và repository:**

```java
public TransactionDTO settleSavingsDeposit(Long userId, Long depositId) {
    SavingsDeposit deposit = savingsDepositRepository.findByIdAndUserId(depositId, userId)
            .orElseThrow(() -> new org.springframework.web.server.ResponseStatusException(
                    org.springframework.http.HttpStatus.NOT_FOUND, "Không tìm thấy sổ tiết kiệm"));
```

```java
java.util.Optional<SavingsDeposit> findByIdAndUserId(Long id, Long userId);
```

`findByIdAndUserId(depositId, userId)` yêu cầu đồng thời hai điều kiện: ID sổ đúng **và** sổ thuộc user đang gọi. Đó là derived query của Spring Data, tương đương lọc `id = ? AND user_id = ?`, với giá trị được bind vào query.

Không có kết quả → `404` và dừng trước thay đổi trạng thái, số dư, bút toán. Sổ không tồn tại và sổ của người khác có cùng thông báo, không hé lộ ID hợp lệ. `toggleAutoRollover` sử dụng cùng cách truy vấn.

Tái cân bằng cũng truyền owner thay vì gọi hàm chỉ có ID:

```java
Long depositId = Long.parseLong(action.getTicker());
ledgerService.settleSavingsDeposit(userId, depositId);
```

Không còn overload public `settleSavingsDeposit(depositId)` bỏ qua user. Các route trong `LedgerController` được chuyển sang `requireCurrentUserId()` thay vì mặc định user `1`; helper thiếu principal trả `401`. Các controller khác ngoài phạm vi bản vá chưa được thay toàn bộ fallback cũ.

Test xác nhận A không đọc/đổi/tất toán dữ liệu của B, không gọi ghi repository, không đổi trạng thái/số dư; B vẫn đổi tái tục và tất toán đúng ví của mình. Test lãi và cân bằng tổng monetary entries vẫn đạt. Đây là unit test với repository giả lập kết hợp MockMvc; chưa chạy kiểm thử tài chính trên DB production.

Đọc file: [LedgerService.java](../backend/src/main/java/com/equifolio/ledger/LedgerService.java).

## 4. Bút toán: kiểm tra chủ giao dịch trước khi trả dữ liệu

File `LedgerService.java`, hàm `getEntriesByTransactionId`. Code cũ:

```java
public List<Entry> getEntriesByTransactionId(Long transactionId) {
    return entryRepository.findByTransactionId(transactionId);
}
```

A chỉ cần đổi transaction ID trên URL để yêu cầu entries của B. Filter xác thực chặn khách chưa đăng nhập, nhưng không kiểm tra giao dịch thuộc ai.

**Code mới:**

```java
public List<Entry> getEntriesByTransactionId(Long userId, Long transactionId) {
    if (!transactionRepository.existsByIdAndUserId(transactionId, userId)) {
        throw new org.springframework.web.server.ResponseStatusException(
                org.springframework.http.HttpStatus.NOT_FOUND, "Không tìm thấy giao dịch");
    }
    return entryRepository.findByTransactionId(transactionId);
}
```

```java
boolean existsByIdAndUserId(Long id, Long userId);
```

Controller truyền `SecurityUtils.requireCurrentUserId()` vào service. Nếu giao dịch không thuộc user, service trả `404` trước khi gọi repository entries. Nếu giao dịch của chính user hợp lệ nhưng chưa có entries, vẫn trả danh sách rỗng, không nhầm với giao dịch không tồn tại.

`GlobalExceptionHandler.handleResponseStatus` giữ nguyên HTTP status của `ResponseStatusException`; nếu chỉ ném exception mà để handler tổng quát bắt, lỗi quyền truy cập có thể bị biến thành `500`.

Test HTTP xác nhận user ID thật từ principal được truyền qua và giữ `404`; test service xác nhận nhánh bị từ chối không đọc entries của nạn nhân.

## 5. Market: vì sao chỉ xem web mà trước đây vẫn gọi được thao tác ghi?

File `SecurityConfig.java`. Code cũ cho phép tất cả HTTP method dưới một prefix:

```java
.requestMatchers("/api/v1/market/**").permitAll()
```

Trong khi đó `MarketController` có handler ghi. Ví dụ:

```java
@PostMapping("/sync-external")
public ResponseEntity<ApiResponse<Map<String, Object>>> triggerExternalSync() {
    Map<String, Object> syncResult = externalMarketSyncService.syncAllExternal(true);
    return ResponseEntity.ok(ApiResponse.success("Đã đồng bộ giá Vàng và Biểu Lãi Suất Ngân Hàng thành công", syncResult));
}
```

`permitAll()` áp dụng cả POST, nên chưa đăng nhập vẫn tới được handler. POST `/stocks` còn gọi service tạo asset dùng chung; `/sync` và `/sync-external` gọi sync tới nguồn ngoài và DB. Ẩn nút frontend đơn thuần không ngăn được người tự gửi HTTP request.

**Code mới tại filter:**

```java
.requestMatchers(HttpMethod.GET, "/api/v1/market/**").permitAll()
.requestMatchers("/api/v1/market/**", "/api/v1/copilot/key").denyAll()
```

Rule được xét theo thứ tự: GET market được đọc công khai; các method market còn lại bị `denyAll`. OPTIONS vẫn được phép phục vụ CORS preflight, không phải quyền thực hiện thao tác ghi. Rule cũng chặn endpoint key Copilot đã bỏ.

Ba handler POST `/market/sync`, `/market/sync-external`, `/market/stocks` đã được gỡ. Tác vụ startup/scheduled sync hiện có vẫn nằm trong service và job server. Không thêm đường gọi quản trị công khai thay thế.

**Chặn đường ghi gián tiếp:** `executeTrade` trước đây tự tạo asset chưa tồn tại. Nếu chỉ đóng `/market/stocks` thì user vẫn tạo asset qua đặt lệnh. Bản vá thay nhánh đó bằng kiểm tra mã phải có sẵn:

```java
Asset asset = assetRepository.findById(cleanTicker)
        .orElseThrow(() -> new IllegalArgumentException("Mã tài sản chưa được hệ thống hỗ trợ"));
```

**Đường GET cũng không tự sync khi cache trống.** Code cũ của `DnseMarketDataService.getVNIndexSummary`:

```java
public Map<String, Object> getVNIndexSummary() {
    if (vnIndexSummaryCache.isEmpty()) {
        syncVNIndex();
    }
    return new LinkedHashMap<>(vnIndexSummaryCache);
}
```

Code mới:

```java
public Map<String, Object> getVNIndexSummary() {
    // HTTP reads must not trigger ingestion; scheduled server jobs populate this cache.
    return new LinkedHashMap<>(vnIndexSummaryCache);
}
```

Cache chưa có dữ liệu → service market hiện tại báo chưa có dữ liệu (`409`) thay vì tải/ghi benchmark theo request web. Scheduled sync sẽ điền cache. API quote đọc trực tiếp nguồn ngoài vẫn tồn tại, nhưng không tạo asset hoặc lưu giá chung; quota/rate limit của API đọc nằm ngoài sáu lỗi này.

Frontend bỏ nút ép đồng bộ lãi suất và các hàm POST liên quan. Watchlist cá nhân vẫn thêm được mã đã có trong dữ liệu server, chỉ ghi danh sách cá nhân trong trình duyệt. Sổ cái từ chối mã chưa được hỗ trợ thay vì tự đăng ký. Thêm mã chung sau này cần quy trình seed/migration hoặc tác vụ vận hành server riêng; bản vá không tạo endpoint thay thế.

Test HTTP thử POST/PUT/PATCH/DELETE với cả khách và user đăng nhập: tương ứng `401`/`403`, không tới service. Test đọc cache trống xác nhận không HTTP ra ngoài/không ghi repository. Các test sync server, warmup VN-Index hiện có vẫn chạy.

Đọc file: [SecurityConfig.java](../backend/src/main/java/com/equifolio/auth/SecurityConfig.java).

## 6. Giá thực hiện giao dịch và giá thị trường phải tách biệt

File `LedgerService.java`, hàm `executeTrade`. Code cũ:

```java
BigDecimal price = req.getPrice();
if (price == null || price.compareTo(BigDecimal.ZERO) <= 0) {
    price = marketService.getLatestPrice(asset.getTicker());
}
if (price.compareTo(BigDecimal.ZERO) <= 0) {
    throw new IllegalArgumentException("Giá giao dịch không hợp lệ cho mã " + cleanTicker);
}

marketService.saveOrUpdatePrice(asset, price);
```

`price` là giá do user nhập, hợp lệ khi ghi nhận một giao dịch thực hiện ở thời điểm khác. Nhưng `saveOrUpdatePrice` lưu nó vào bảng market price chung. Ví dụ A ghi giao dịch HPG giá 98.765 thì định giá danh mục B có thể lấy giá đó cho cùng mã.

**Code mới:** không còn lời gọi `saveOrUpdatePrice`; vẫn dùng giá thực hiện để tính tiền và bút toán của giao dịch.

```java
BigDecimal price = req.getPrice();
if (price == null || price.compareTo(BigDecimal.ZERO) <= 0) {
    price = marketService.getLatestPrice(asset.getTicker());
}
if (price.compareTo(BigDecimal.ZERO) <= 0) {
    throw new IllegalArgumentException("Giá giao dịch không hợp lệ cho mã " + cleanTicker);
}

BigDecimal qty = req.getQuantity();
BigDecimal grossMoney = qty.multiply(price).setScale(0, RoundingMode.HALF_EVEN);
BigDecimal fee = grossMoney.multiply(new BigDecimal("0.001")).setScale(0, RoundingMode.HALF_EVEN);
```

Giá thực hiện vẫn được lưu dưới dạng monetary value của entries, mô tả giao dịch và số dư theo luồng sổ cái hiện tại; bản vá không thêm cột execution price mới. Quote chung tiếp tục đến từ luồng market ingestion server.

Test chạy cả BUY và SELL, kiểm tra monetary entries mang đúng giá thực hiện, tổng entries cân bằng, không gọi cập nhật giá chung và không tạo asset. Không tự sửa bảng giá lịch sử: muốn làm sạch cần đối chiếu nguồn giá tin cậy và xác định thời gian ảnh hưởng trước.

## 7. Copilot: vì sao key của một user ảnh hưởng toàn hệ thống?

Spring `@Service` mặc định là singleton: một instance phục vụ nhiều request/user. `volatile` chỉ giúp thấy giá trị cập nhật giữa các thread, không tạo vùng lưu trữ riêng cho từng user.

Code cũ trong `CopilotService.java`:

```java
private volatile String runtimeApiKey = null;
```

```java
public void setRuntimeApiKey(String key) {
    if (key != null && !key.trim().isEmpty()) {
        this.runtimeApiKey = key.trim();
    } else {
        this.runtimeApiKey = null;
    }
}

public String getEffectiveApiKey(String overrideKey) {
    if (overrideKey != null && !overrideKey.trim().isEmpty()) {
        return overrideKey.trim();
    }
    if (runtimeApiKey != null && !runtimeApiKey.trim().isEmpty()) {
        return runtimeApiKey.trim();
    }
```

Endpoint cũ cho mọi user đã đăng nhập thay giá trị này:

```java
@PostMapping("/key")
public ResponseEntity<ApiResponse<Map<String, Object>>> updateApiKey(@RequestBody(required = false) Map<String, String> payload) {
    String apiKey = payload != null ? payload.get("apiKey") : null;
    copilotService.setRuntimeApiKey(apiKey);
```

A lưu key → field singleton đổi → request sau của B có thể dùng key A. A cũng có thể thay bằng key sai để ảnh hưởng các request đang dựa vào API key chung. Service account vẫn có ưu tiên cao hơn, nên ảnh hưởng thực tế phụ thuộc credential đang dùng.

**Code mới chỉ lấy key từ cấu hình server:**

```java
public String getEffectiveApiKey() {
    if (configuredApiKey != null && !configuredApiKey.trim().isEmpty()) {
        return configuredApiKey.trim();
    }
    String envKey = System.getenv("GEMINI_API_KEY");
    if (envKey != null && !envKey.trim().isEmpty()) {
        return envKey.trim();
    }
    return null;
}
```

`runtimeApiKey`, setter và handler `/copilot/key` đã bị xóa. Không còn overload `processMessage(..., clientApiKey)`. Thứ tự gọi AI vẫn là service account → API key server → local RAG khi không có credential hoặc gọi AI thất bại.

Request chat cũ không được âm thầm ghi hoặc dùng key: giữ field tương thích chỉ để validation từ chối giá trị khác null.

```java
// Legacy field is retained only to explicitly reject old clients.
@jakarta.validation.constraints.Null(message = "API key cá nhân không còn được hỗ trợ")
private String apiKey;
```

`@Valid` tại controller kiểm tra `@Null`; chuỗi rỗng cũng khác null nên trả `400`. Request thiếu `apiKey` hoặc đặt null vẫn dùng credential server. Không phản chiếu giá trị key bị từ chối trong response validation.

**Frontend mới chỉ gửi message:**

```typescript
export async function sendCopilotMessage(message: string): Promise<{ reply: string; references: string[] }> {
  try {
    const res = await fetch(`${API_BASE}/copilot/chat`, {
      method: 'POST',
      headers: getAuthHeaders(),
      credentials: 'include',
      body: JSON.stringify({ message })
    });
```

Hàm lưu/gửi key cá nhân đã bị bỏ. Khi khởi động, ứng dụng dọn key cũ khỏi localStorage:

```typescript
// Remove credentials retained by older versions. They are never sent to the server.
try {
  localStorage.removeItem('gemini_api_key');
} catch {
  // Storage can be unavailable in private/restricted browser contexts.
}
```

Nếu storage bị trình duyệt chặn, ứng dụng vẫn render và không đọc/gửi key đó. Trong source hiện tại không có form nhập key đang được sử dụng; phần cần loại bỏ là API helper và luồng backend.

Fallback status frontend trước đây giả báo đã có service account dù API status lỗi. Nay `hasApiKey=false`, `serviceAccountLoaded=false`, `authMode=UNKNOWN`; backend không có credential báo `LOCAL_RAG`. “Không lấy được trạng thái” không đồng nghĩa “đã cấu hình AI”.

Các test AI dùng mock HttpClient, không gửi key/test prompt ra Google. Frontend test còn thử gọi hàm JS bằng tham số key cũ: payload thực tế vẫn chỉ có `message`.

Đọc file: [CopilotService.java](../backend/src/main/java/com/equifolio/copilot/CopilotService.java).

## 8. Kết quả kiểm thử và cách chạy lại

Kiểm thử thực hiện trên bản sao source trong `/tmp/equifolio-security-build`, Maven/JDK 21 trong container tạm có giới hạn tài nguyên. Không mount `.env`, DB volume hoặc network Docker production. Frontend dùng Node 22 với `npm ci`; các test AI không dùng credential thật.

| Lượt kiểm tra | Kết quả |
|---|---|
| Toàn bộ backend trước vá | 93 test: 83 đạt, 7 bỏ qua, 2 failure + 1 error |
| Toàn bộ backend sau vá | 110 test: 100 đạt, 7 bỏ qua, 2 failure + 1 error |
| Nhóm test trực tiếp bản vá và hồi quy | 34/34 đạt; không failure/error/skip |
| Frontend `npm run test:security` | 3/3 đạt |
| Frontend `npm run build` | Đạt; còn cảnh báo kích thước bundle có sẵn |
| Kiểm tra diff | Đạt với cấu hình xét CRLF là line ending |

Ba lỗi còn lại xuất hiện **cả trước và sau vá**:

1. `ShockOnnxContractTest.fullEnsembleMatchesPythonForColdAndCarriedEma`: checksum `contract.json` không khớp manifest.
2. `EmbeddedOnnxModelTest.load`: không nạp được model vì cùng lỗi checksum `contract.json`.
3. `NativeRegimeLifecycleTest.managedWorkerReceivesDatabaseAndDailySettingsAndStopsWithBackend`: timeout 10 giây; container Maven không có Python worker runtime cần cho test.

Đã đối chiếu checksum file hiện tại: chuyển CRLF sang LF trên bản đọc trong bộ nhớ tạo đúng hash manifest mong đợi. Không sửa file model/manifest hoặc đổi kỳ vọng test để làm xanh kết quả. Bảy test DB/integration có điều kiện môi trường bị bỏ qua do không cung cấp database validation. Vì vậy **không công bố toàn bộ backend test đã đạt** và chưa có bằng chứng integration với PostgreSQL thật cho bản vá.

Lệnh backend (chạy trong môi trường test tách biệt, không dùng DB production):

```bash
cd backend
mvn test
mvn -Dtest=AuthLoginSecurityTest,SecurityRoutesTest,LedgerOwnershipSecurityTest,LedgerPostingTest,LedgerSettlementTest,TaaRebalanceRegressionTest,CopilotServiceTest,MarketReadIsolationTest,VNIndexSyncTest,VNIndexWarmupTest test
```

Lệnh frontend:

```bash
cd frontend
npm ci
npm run test:security
npm run build
```

Chi tiết từng suite, lỗi baseline và kết quả sau vá: [security-fix-test-results-2026-10-23.json](security/security-fix-test-results-2026-10-23.json).

### Phân tích ảnh hưởng trước khi sửa

Đã thiết lập GitNexus tạm bên ngoài repo và chạy impact upstream cho 206 mục/candidate trước các thay đổi chính; phân tích bổ sung `getVNIndexSummary` trước khi sửa đường cache. Tất toán được đánh giá HIGH; các lớp/service tài chính có phạm vi HIGH/CRITICAL. Các caller quan trọng đã đối chiếu bằng tìm kiếm code và cập nhật: controller, optimizer, frontend Market/Savings/Ledger, cùng các test.

`detect-changes` sau vá nhận diện 25 tracked file, 85 symbol, 122 luồng ảnh hưởng, mức critical. Đây là độ rộng tác động thay đổi, không phải khẳng định còn 122 lỗi. Số liệu là kết quả công cụ trên index trước sửa; file test/tài liệu mới chưa được ánh xạ đầy đủ. Công cụ cảnh báo giới hạn suy luận caller và cắt bớt flow; không dùng kết quả “không có caller” làm bằng chứng code không được dùng. FTS được tắt; không tạo embedding hoặc gửi source tới dịch vụ AI.

## 9. Đưa bản vá lên server sau này

Phần này là hướng dẫn, **chưa được thực hiện**:

1. Review diff và báo cáo; xử lý hoặc xác nhận các lỗi baseline ONNX/worker trước khi quyết định release. Chạy integration trên PostgreSQL validation riêng với migration/schema giống production.
2. Kiểm tra credential Copilot được cấu hình từ server. Nếu không có credential, cơ chế dự phòng local vẫn hoạt động; không nhập key từ web nữa.
3. Build lại backend và frontend từ cùng bản source đã duyệt. Lên lịch cập nhật cả hai; frontend cũ vẫn có thể gửi request vào các API đã bị đóng và nhận `401/403/400`.
4. Smoke test bằng hai tài khoản test: login, bút toán, savings, trade, rebalance, market GET và Copilot. Không dùng tất toán tài khoản thật để thử lỗi.
5. Kiểm tra các scheduled job tiếp tục đồng bộ; cache VN-Index ban đầu có thể chưa có dữ liệu cho tới lượt sync server. Theo dõi log auth `401`, truy cập đối tượng `404`, market write `403` và lỗi AI/sync.
6. Xem xét riêng việc đổi mật khẩu demo yếu và thu hồi phiên nếu nghi có người đã đăng nhập. JWT đã phát không tự hết hiệu lực khi xóa bypass; đổi JWT secret làm đăng xuất toàn bộ user nên cần quyết định vận hành riêng.
7. Nếu từng dùng key cá nhân với cơ chế cũ, cân nhắc revoke/rotate tại provider. Dọn localStorage không thu hồi được key đã bị sao chép. Tương tự, giá lịch sử có thể cần khôi phục từ nguồn tin cậy, nhưng không sửa tự động khi chưa xác định bản ghi ảnh hưởng.

Không có migration schema trong bản vá. Các điểm ngoài phạm vi như cookie Secure/CSRF, rate limit, dependency cũ, firewall/IAM và browser headers vẫn cần xử lý ở đợt riêng theo báo cáo rà soát. Nếu cần rollback, ưu tiên cô lập chức năng hoặc maintenance; dùng lại source cũ cũng mở lại các lỗi đã nêu.
