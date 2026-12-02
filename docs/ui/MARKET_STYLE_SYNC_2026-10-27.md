# Đồng bộ thiết kế Thị trường — 27/10/2026

Đã thiết kế lại tab Thị trường theo ngôn ngữ giao diện Tổng quan tài sản và So sánh đầu tư mà chủ dự án cung cấp: nền workspace chung, dải số liệu mở, đường phân cách mảnh và vùng biểu đồ nền phẳng.

## Thay đổi

- Gộp VN-Index và ba mã biến động đáng chú ý vào dải `vnx-stat-strip`/`vnx-stat`, dùng typography và khoảng cách sẵn có. Bỏ banner gradient và các khung bo góc bọc nội dung.
- Dòng theo dõi thành hàng gọn có đường phân cách. Bỏ câu “Lưu trên trình duyệt này · riêng từng tài khoản”; cơ chế lưu và phân tách theo tài khoản vẫn giữ nguyên. Thông báo lỗi lưu vẫn xuất hiện khi trình duyệt từ chối ghi.
- Danh sách mã rộng 280px trên desktop, ngăn với biểu đồ bằng đường dọc; bộ lọc ngành có hàng riêng để không bị ép mất chữ. Màn hình nhỏ xếp dọc, danh sách có vùng cuộn và chọn mã vẫn đưa tới phần chi tiết.
- Biểu đồ VN-Index/cổ phiếu dùng mặt phẳng sáng/tối, bỏ viền bao và bo góc. Giữ bộ chỉ báo, nến/đường giá, khoảng thời gian, RSI và zoom.
- Thị trường vàng dùng dải ba số liệu mua/bán/chênh lệch và biểu đồ cùng phong cách. Khối Pro và kết quả model giảm khung lồng nhau, giữ các nút và thông báo giả lập.
- Bỏ nhãn nguồn “DNSE” ở dòng phiên và chú thích biểu đồ/chi tiết nguồn của khối dự báo. Không sửa dữ liệu nguồn, API hay tên doanh nghiệp có chứa tên DNSE.

Phạm vi source: `MarketTab.tsx`, `StockResearch.tsx`, `GoldMarket.tsx`, `ProStockForecast.tsx`, `StockPriceChart.tsx`. Không thêm thư viện, font hoặc ảnh tạo mới; không thêm CSS toàn cục. Compose chỉ cập nhật tag image frontend cho lần triển khai này.

## Kiểm chứng

- Build TypeScript/Vite qua.
- 31 test UI và 5 test bảo mật frontend qua.
- Browser VN-Index hiện có qua: mặc định VN-Index, chọn cổ phiếu thay thế biểu đồ, quay lại chỉ số, lọc VN30/VN100, mobile và chuyển vàng/cổ phiếu.
- Browser giao diện qua trên preview và web cổng 80: bốn cột số liệu phẳng; nhãn nguồn và câu lưu trình duyệt được bỏ; theo dõi vẫn giữ sau reload; tìm mã/lọc VN30; nến/đường giá; khối dự báo; vàng và đổi loại vàng; 390px không tràn ngang sau khi biểu đồ hoàn tất resize; không có lỗi JavaScript.
- Đã xem screenshot desktop sáng/tối, chi tiết cổ phiếu, vàng và mobile. Hình ảnh và kết quả nằm trong [market-redesign-evidence](market-redesign-evidence/).
- Browser kiểm tra giao diện chỉ đọc API thật; chặn mọi request ghi tới API. Chỉ thay đổi watchlist trong context trình duyệt kiểm tra, không tạo tài khoản hoặc giao dịch trên hệ thống.

GitNexus: `StockResearchPanel`, `GoldMarket`, `ProStockForecast`, `StockPriceChart` có mức LOW, mỗi component có một caller trực tiếp; các luồng liên quan đi qua StockResearchPanel/MarketTab. MarketTab không có cạnh caller được resolve vì lazy loading; đã đối chiếu trực tiếp import và nơi render trong App.tsx. Chỉ đổi trình bày, không sửa hàm tính toán hoặc luồng request.

## Triển khai

Image frontend mới: `equifolio-market-redesign-frontend:20261027`. Đã dùng `docker compose up -d --no-build --no-deps frontend`, giữ nguyên container backend và cấu hình bảo mật nginx của đợt trước.

Tag quay lui: `equifolio-market-redesign-before:20261027`. Bản sao source của năm component và Compose trước đợt này ở `~/.local/state/equifolio-market-redesign-before/`. Không commit/push vì workspace vẫn có các thay đổi trước đó.
