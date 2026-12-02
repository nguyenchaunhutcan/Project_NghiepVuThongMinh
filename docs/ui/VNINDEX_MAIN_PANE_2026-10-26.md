# VNINDEX mặc định trong khung biểu đồ chính — 26/10/2026

Mở Thị trường/Cổ phiếu mặc định hiển thị VNINDEX cạnh danh sách mã. Chọn cổ phiếu thay toàn bộ khung bằng biểu đồ nến, chi tiết và dự báo của mã đó. Nút VNINDEX luôn ở đầu danh sách cho phép quay lại. Bộ lọc VN30/VN100 và danh sách theo dõi không che hoặc thay VNINDEX ngầm. Khối “Góc nhìn toàn thị trường” ở dưới đã được gộp vào khung chính, không còn biểu đồ VNINDEX trùng lặp.

`MarketTab.tsx` truyền biểu đồ VNINDEX và RegimeIndicator hiện có qua prop indexView. `StockResearch.tsx` giữ lựa chọn mặc định VNINDEX, chỉ tải lịch sử cổ phiếu và hiện ProStockForecast khi chọn cổ phiếu. Chuyển sang vàng và quay lại mở mặc định VNINDEX. Dự báo VNINDEX giữ horizon từ plan; dự báo từng mã vẫn là bộ ba T+20. Không sửa backend, model hay dữ liệu tài chính.

GitNexus trước sửa: MarketTab LOW (1 caller/1 process/1 module); StockResearch, StockResearchPanel và choose LOW (1 caller/2 processes/2 modules). Lifecycle và callbacks kiểm tra bổ sung bằng browser. Các script browser cũ cho nến/model đã đổi setup sang chọn FPT rõ ràng vì mặc định mới là VNINDEX.

Build frontend thành công; 19 UI tests pass. Browser preview kiểm tra: default chỉ có một VNINDEX, không tải FPT ngầm; chọn FPT đổi sang nến và dự báo riêng; quay lại chỉ số bỏ các phần riêng cổ phiếu; bộ lọc VN30/VN100 và watchlist; mobile 390px chuyển qua lại không tràn; vàng vẫn riêng. Không có lỗi JavaScript.

Triển khai frontend image equifolio-index-pane-frontend:20261026. Rollback frontend: equifolio-index-pane-frontend-before:20261026. Backend giữ equifolio-universal-backend:20261026. Override riêng trong ~/.local/state/equifolio-index-pane-rollout/override.json; khi dùng compose giữ các override runtime hiện hành. Không có migration DB.

Sau triển khai: cùng sáu nhóm kiểm tra browser trên localhost production đều pass; không có lỗi JavaScript. Đã dọn container preview.
