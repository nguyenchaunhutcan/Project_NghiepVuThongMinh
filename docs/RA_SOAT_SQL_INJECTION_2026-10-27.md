# Rà soát SQL injection — 27/10/2026

## Kết luận và phạm vi

Chưa phát hiện điểm SQL injection từ input HTTP trong các luồng mã đã rà soát. Đây là kiểm tra mã nguồn và quyền database hiện tại, không phải kết luận an toàn tuyệt đối hoặc kết quả pentest toàn bộ ứng dụng. Không gửi payload khai thác, không chạy sqlmap và không sửa dữ liệu production.

Đã tìm các JDBC query/update/batchUpdate, JPA @Query/nativeQuery, Statement/PreparedStatement, chuỗi SQL ghép động, chọn bảng/cột/ORDER BY từ input và SQL động trong migration. Đối chiếu các luồng đăng nhập/tài khoản, quản trị/tìm user, thị trường/lịch sử, danh mục/hiệu suất, mục tiêu, phân bổ, dự báo, kho tri thức AI, onboarding và quota AI mới.

## Những điểm đã kiểm tra

| Luồng | Cơ chế hiện tại | Nhận xét |
|---|---|---|
| Đăng nhập, email, tài khoản | Spring Data repository với tham số | Không ghép username/email vào cú pháp SQL |
| Tìm kiếm user quản trị | SQL cố định, ILIKE ? và bind `%` + term + `%` | Dấu nháy trong term là dữ liệu; wildcard vẫn là ngữ nghĩa tìm kiếm, không phải SQL injection |
| Mã cổ phiếu, rổ VN30/VN100 | Bind tham số JDBC; ticker kiểm tra định dạng, group allowlist | Không lấy tên bảng/cột SQL trực tiếp từ người dùng |
| Quota AI mới | user_id=?, các giá trị ngày/count/recent_calls được bind | Không ghép input câu hỏi vào SQL; user ID lấy từ phiên xác thực |
| Onboarding mới | SQL cố định và tham số ? | Không ghép step/userId thành cú pháp SQL |
| Mục tiêu tài chính | Insert/update/delete dùng bind; sửa/xóa thêm điều kiện user_id | Title là dữ liệu; kiểm soát sở hữu vẫn là vấn đề riêng cần giữ |
| KnowledgeService.search | Có .formatted/access và nối các đoạn SQL | Đã đối chiếu: các mảnh cấu trúc là hằng nội bộ; query, user và vector qua danh sách args bind riêng |
| Native @Query, ORDER BY | SQL/JPQL cố định, tham số đặt tên | nativeQuery không tự nguy hiểm nếu không ghép input |
| BankInterestRateRepository | Có dấu + nối chuỗi annotation | Chỉ nối các hằng SQL tại compile time, không phải nối dữ liệu request |
| DatabaseMigrationRunner | Có Statement và execute kết quả SELECT format(...) | Job migration tách khỏi web; mật khẩu từ môi trường được bind và quote qua PostgreSQL %L, không có luồng HTTP đưa SQL tùy ý vào đây |

Các file tiêu biểu:

- `backend/src/main/java/com/equifolio/auth/AuthService.java`
- `backend/src/main/java/com/equifolio/profile/UserRepository.java`
- `backend/src/main/java/com/equifolio/subscription/SubscriptionService.java`
- `backend/src/main/java/com/equifolio/market/StockHistoryController.java`
- `backend/src/main/java/com/equifolio/market/MarketUniverseController.java`
- `backend/src/main/java/com/equifolio/copilot/KnowledgeService.java`
- `backend/src/main/java/com/equifolio/copilot/AiUsageLimiter.java`
- `backend/src/main/java/com/equifolio/account/OnboardingService.java`
- `backend/src/main/java/com/equifolio/goals/GoalService.java`
- `backend/src/main/java/com/equifolio/DatabaseMigrationRunner.java`

## Ví dụ phân biệt

Đang dùng:

```java
jdbc.queryForObject(
    "SELECT steps FROM account_onboarding WHERE user_id=?",
    Integer.class,
    userId
);
```

Cần tránh khi phát triển tiếp:

```java
// Ví dụ minh họa nguy hiểm, không phải đoạn được phát hiện trong code hiện tại.
String sql = "SELECT * FROM users WHERE username='" + input + "'";
```

Parameter binding giữ giá trị tách khỏi cấu trúc lệnh SQL. Kiểm tra regex hay giới hạn độ dài chỉ bổ sung; không thay thế bind. Các lựa chọn cấu trúc như tên cột/sort phải dùng mapping allowlist cố định nếu được thêm sau này.

## Quyền database và rate limit

Đã truy vấn chỉ đọc pg_roles: equifolio_app có rolsuper=false, rolcreatedb=false, rolcreaterole=false. Quyền hạn thấp hơn giúp giảm thiệt hại nếu có lỗi, không chứng minh ứng dụng không có SQL injection và không thay thế parameter binding.

Rate limit vừa thêm chỉ giảm tốc độ gửi request, không sửa hoặc ngăn chắc chắn SQL injection. Một request SQL injection vẫn có thể nguy hiểm nếu câu SQL được viết sai, dù chưa chạm rate limit.

Nguồn đối chiếu: [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html).

Lần rà soát này không tìm thấy điểm cần sửa SQL, không thay code/chạy lại deployment. Chưa có kiểm thử payload trên môi trường staging riêng trong phạm vi lần kiểm tra này.
