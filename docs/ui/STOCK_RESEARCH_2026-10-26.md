# Hoàn thiện luồng quan sát cổ phiếu — 26/10/2026

## Kết quả

Màn Thị trường chuyển từ biểu đồ VNINDEX và bảng giá dài sang luồng **tìm mã → xem chi tiết/biểu đồ → xem dự báo → lưu theo dõi**. Góc nhìn VNINDEX vẫn có ở khối mở rộng cuối trang, tab Vàng và giao dịch mô phỏng vẫn dùng luồng hiện có.

- Thanh VNINDEX gọn, nhóm ba mã biến động mạnh theo độ lớn phần trăm trong dữ liệu hệ thống; mỗi mã ghi phiên giá. Đây không phải gợi ý mua/bán.
- Tìm mã/tên doanh nghiệp không phân biệt dấu tiếng Việt; lọc ngành, sắp xếp A–Z/tăng/giảm và lọc danh sách đã theo dõi. Có trạng thái không tìm thấy và nút đặt lại.
- Chi tiết mã có tên, ngành, giá, phiên dữ liệu; biểu đồ đóng cửa, MA20/50/200, RSI và khoảng thời gian. Không dựng biểu đồ giả khi thiếu dữ liệu.
- Chọn mã truyền sang Logistic/CatBoost/RBF. Đổi mã xóa kết quả cũ; kết quả request chậm của mã cũ không được hiển thị dưới mã mới. Quyền Pro/Admin, circuit breaker và thanh toán chỉ giả lập được giữ nguyên.
- Theo dõi/bỏ theo dõi từ danh sách hoặc chi tiết, ghim mã ở đầu trang; tối đa 50 mã, lưu riêng guest/account ID trên **trình duyệt hiện tại**, không đồng bộ server/thiết bị. JSON sai định dạng được xử lý an toàn; lưu thất bại có thông báo, không tuyên bố đã lưu thành công.
- Mobile chuyển thành bố cục dọc, chọn mã tự cuộn tới chi tiết; sáng/tối theo theme hiện có. Giảm thông tin giá lặp lại trên biểu đồ, giữ các điều khiển.

## Code

| File | Vai trò |
|---|---|
| `frontend/src/components/tabs/MarketTab.tsx` | Thanh thị trường, dữ liệu giá, tab Vàng, khu VNINDEX mở rộng, drawer giao dịch |
| `frontend/src/components/market/StockResearch.tsx` | Tìm/lọc/sắp xếp, mã nổi bật, watchlist, chi tiết, lịch sử giá, chuyển mã cho dự báo |
| `frontend/src/utils/stockResearch.ts` | Khóa lưu theo account, kiểm tra watchlist, chuẩn hóa tìm kiếm tiếng Việt |
| `frontend/src/components/market/ProStockForecast.tsx` | Nhận `selectedTicker` tùy chọn; bỏ kết quả thuộc mã cũ; tăng tương phản nhãn giả lập ở dark theme |
| `frontend/src/components/charts/TechnicalPriceChart.tsx` | Thêm `showSummary` mặc định true; màn chi tiết mới đặt false để không lặp giá, các màn cũ giữ nguyên |
| `frontend/src/index.css` | Gradient nhẹ trong góc quan sát, dùng palette hiện có |
| `backend/src/main/java/com/equifolio/market/StockHistoryController.java` | API lịch sử giá đọc từ DB, không gọi nguồn ngoài |

`GET /api/v1/market/stock-history?ticker=FPT`: public giống bảng giá hiện có, chuẩn hóa ticker, kiểm regex 2–12 ký tự A–Z/0–9, query tham số hóa và join assets chỉ lấy STOCK. Trả tối đa 800 phiên mới nhất, sắp tăng dần theo ngày, cache 60 giây; ticker không hợp lệ trả 400, mã không có dữ liệu trả danh sách rỗng. Không ghi DB, không tạo asset, không thêm migration/dependency/model/data download.

Dùng lịch sử `market_prices` đã có trong dự án; giá và lịch sử dự báo có thể khác ngày, được ghi rõ trên UI. CatBoost/RBF vẫn là snapshot 23/10/2026, chưa có daily feature refresh. Vòng này chưa thêm sổ dự báo để tự chấm đúng/sai sau 20 phiên.

Key mới `equifolio_watchlist_v2:{guest|userId}`. Key global `equifolio_custom_watchlist` cũ vẫn được giữ nguyên; không tự gán danh sách global chưa rõ chủ sở hữu vào từng tài khoản. Người dùng có thể ghim lại từ các mã hệ thống đang hỗ trợ.

## Kiểm thử

- Frontend production build pass. 16 UI/unit test pass (gồm kiểm JSON watchlist, giới hạn, chống trùng, phân tách key và tìm tên không dấu); 5 security test pass.
- Backend package pass, 9 test targeted: 2 route lịch sử mới, phân quyền UserRole, dự báo/CSRF/gói và circuit breaker.
- Browser trên clone DB riêng: lịch sử thật hơn 200 điểm, thứ tự ngày/giá hợp lệ, mã sai 400; tìm Hòa Phát bằng `hoa phat`; chart đúng mã; lưu hai mã/lọc/tải lại; empty search reset; light/dark; viewport 390 px không tràn ngang; điều hướng Vàng; Pro chạy cả ba model HPG; đổi mã xóa kết quả; modal gói giả lập; drawer giao dịch mở đúng luồng mà không gửi lệnh; guest và hai account không dùng chung watchlist.
- Test không tạo tài khoản hay giao dịch trên DB thật. Source E2E: `frontend/tests/stock-research.browser.cjs`, cố định cổng preview 18085 và container test; không đổi thành URL production.
- GitNexus trước sửa: MarketTab LOW (App trực tiếp), `fetchPrices` HIGH (2 phụ thuộc trực tiếp, 2 flow); TechnicalPriceChart HIGH (VNIndexChart/GoldMarket trực tiếp). Đã cảnh báo và giữ tương thích mặc định. ProStockForecast chưa có trong index, đã kiểm tra trực tiếp nơi dùng; không sửa auth/quyền/billing trong vòng này.

Working tree có nhiều thay đổi trước vòng này; không coi toàn bộ diff là thay đổi giao diện mới và không tự commit.

## Hình đối chiếu

[Trước](stock-research-20261026/before.png) · [Sau, sáng](stock-research-20261026/after-light.png) · [Sau, tối](stock-research-20261026/after-dark.png) · [Mobile](stock-research-20261026/mobile.png)

Bổ sung browser test lỗi: mất lịch sử giá → báo lỗi → thử lại thành công; chọn HPG từ mobile cuộn tới chi tiết; biểu đồ VNINDEX và tab Vàng hoạt động; chặn localStorage có thông báo lưu thất bại. Source: `frontend/tests/stock-research-failures.browser.cjs`.

## Triển khai

Build từ đúng artifact đã kiểm thử, dùng image `equifolio-stock-backend:20261026` và `equifolio-stock-frontend:20261026`. Giữ toàn bộ biến runtime cũ, gồm cờ demo và bootstrap admin. Không thêm migration hoặc ghi thay đổi tài chính. Backup và private compose override ở `~/.local/state/equifolio-stock-rollout/` (mode 0700/0600). Image quay lại: `equifolio-stock-backend-before:20261026`, `equifolio-stock-frontend-before:20261026`; giữ nguyên DB nếu rollback.

Giữ dung lượng thấp bằng cách tái sử dụng Node/Maven/Chromium và dữ liệu đã có. Không tải thư viện/model/dữ liệu mới. Container preview/DB clone sẽ được xóa sau smoke test bản chạy; giữ log kiểm thử và hình đối chiếu.

Smoke test sau triển khai: API FPT trả 200 với 641 điểm; ticker sai trả 400. Trình duyệt bản chạy xác minh góc quan sát mới, biểu đồ FPT/HPG, ghim HPG vào localStorage và không có lỗi JavaScript chưa bắt. Không đăng nhập hay gửi lệnh giao dịch trên production trong lượt smoke test.
