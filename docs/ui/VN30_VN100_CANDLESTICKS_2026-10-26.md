# VN30, VN100 và nến Nhật — 26/10/2026

## Thay đổi

Màn cổ phiếu mặc định lọc VN100; có VN30 và Toàn bộ mã. API `GET /api/v1/market/universe?group=VN30` trả 30 thành viên; VN100 trả 100. Nhóm không hợp lệ trả 400. Thành viên VN30 dùng hồ sơ đã đối chiếu SSI ETF trong kho nghiên cứu, hiệu lực 03/08/2026; VN100 giữ nhãn nguồn PROVIDER_REPORTED. Danh sách hiện tại không được dùng để giả định thành phần lịch sử khi backtest.

Biểu đồ cổ phiếu mặc định là nến Nhật: thân tăng/giảm, râu nến, tooltip OHLCV, khối lượng, SMA20/50, tùy chọn SMA200/RSI; đổi đường giá, chọn khoảng và kéo vùng zoom. Đã kiểm tra giao diện sáng/tối và mobile 390px. Biểu đồ VNINDEX/vàng tiếp tục dùng component riêng hiện có.

## Dữ liệu và cách code

Migration V19 thêm `market_stock_daily_bars` khóa `(ticker, trade_date)`, kiểm tra giá dương, biên OHLC hợp lệ và volume không âm. Importer `ml/sync_vn100_data.py` nạp tối đa 800 phiên DNSE/mã từ archive gzip đang có, tách khỏi chuỗi dài dùng huấn luyện. Upsert chỉ cập nhật khi OHLCV thay đổi; chạy lại không nhân bản. Lịch đồng bộ hiện có tiếp tục nạp bảng mới mỗi ngày.

`StockHistoryController` ưu tiên daily bars, bổ sung giá đóng cửa cũ ở ngày chưa có OHLC; thêm open/high/low/volume/source, giữ date/close cho client cũ. Một số ngày trong dữ liệu cũ chỉ có close (kể cả ngày nghỉ): không tạo OHLC giả. Component `StockPriceChart.tsx` vẽ nến qua Recharts sẵn có; `utils/candlesticks.ts` kiểm tra OHLC và tính hình học thân/râu. Phiên thiếu OHLC được thông báo; ETF chỉ có close tự chuyển đường giá.

VNDIRECT dùng ticker VND trong dữ liệu thị trường riêng; tài sản tiền mặt VND vẫn giá 1 và không bị ghi đè. Không thay model, giao dịch hay cấu hình thanh toán giả lập.

## Kiểm tra

- Frontend production build thành công; 19 UI tests và 5 security tests pass.
- Backend route tests: 7 pass, gồm VN30, nhóm không hợp lệ, OHLCV và close-only. Backend package/checks liên quan pass.
- Python chuẩn hóa dữ liệu: 4 tests pass; import lại trên DB thử thành công.
- Browser kiểm tra thành phần 30/100 thực, so OHLCV với archive DNSE, nến tăng/giảm và tooltip, line/candle, range/zoom/RSI, mobile/sáng/tối, VND cash isolation, ETF close-only và thiếu một phiên OHLC. Kết quả trong thư mục kèm báo cáo.
- GitNexus: StockResearchPanel HIGH (1 caller, 2 processes, 3 modules), đã thông báo trước sửa và kiểm tra các luồng liên quan. Importer LOW; route/callback đối chiếu thủ công do graph không đầy đủ.

## Triển khai

Image `equifolio-candles-backend:20261026` và `equifolio-candles-frontend:20261026`; giữ nguyên runtime environment, gồm BILLING_DEMO_ENABLED=true. Sao lưu DB trước V19 và cấu hình riêng trong `~/.local/state/equifolio-candles-rollout` (quyền hạn chế). Image trước được giữ với tag `equifolio-candles-*-before:20261026`. Rollback ứng dụng bằng image trước; V19 là bảng bổ sung nên không cần xóa dữ liệu. Không khôi phục dump đè giao dịch phát sinh sau backup.

Dùng lại dependencies và cache dữ liệu, không tải lịch sử lại hoặc cài thư viện biểu đồ mới. Đã dọn DB/container preview và gộp hardlink các file Maven cache trùng nhau để tiết kiệm dung lượng.

Xác nhận sau triển khai: Flyway V19 thành công; 77.506 daily bars / 100 mã; VN30=30, VN100=100. Toàn bộ 9 nhóm kiểm tra browser trên web đang chạy đều pass; không có lỗi JavaScript. Timer đồng bộ vẫn active. Còn khoảng 700 MB trống trên phân vùng hiện tại sau dọn preview.
