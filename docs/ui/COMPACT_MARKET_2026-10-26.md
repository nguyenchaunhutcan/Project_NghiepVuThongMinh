# Thu gọn ba khối đầu trang Thị trường

Giảm padding/cỡ chữ và khoảng cách giữa khối VNINDEX, góc quan sát, danh sách theo dõi. Metadata trong góc quan sát không còn hộp lớn; biến động đáng chú ý dùng hàng nhỏ. Watchlist được xếp cùng hàng với tiêu đề trên desktop, tự xuống hàng trên mobile. Giữ thao tác chọn mã, thêm/bỏ theo dõi và biểu đồ mặc định VNINDEX.

Đo cùng viewport 1850×1100 và hai mã BCM/BID: VNINDEX 62→46 px; góc quan sát 250,25→142 px; watchlist 112→52 px. Tổng ba khối giảm 43,4%; đầu khung biểu đồ từ y=633,25 lên y=409, giảm 224,25 px. Mobile 390px không tràn ngang, chọn mã trong watchlist và quay về VNINDEX thành công; không lỗi JavaScript.

GitNexus: MarketTab LOW (1 caller/1 process/1 module), StockResearchPanel LOW (1 caller/2 processes/2 modules). Frontend production build thành công. Thay đổi ở MarketTab.tsx và StockResearch.tsx; không sửa backend/data/model.

Frontend image equifolio-compact-market-frontend:20261026; rollback equifolio-compact-market-frontend-before:20261026. Các JSON và ảnh kèm ghi nhận kiểm tra kích thước/bố cục.
