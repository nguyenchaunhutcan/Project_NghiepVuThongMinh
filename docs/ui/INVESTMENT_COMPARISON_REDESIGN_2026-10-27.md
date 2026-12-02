# Đồng bộ thiết kế So sánh đầu tư — 27/10/2026

Thiết kế lại `frontend/src/components/optimizer/InvestmentComparison.tsx` theo bố cục Tổng quan tài sản/Sổ giao dịch hiện có:

- Bỏ viền và bo góc bọc toàn trang; nền trang dùng nền workspace chung.
- Ba kết quả chính thành dải số liệu `vnx-stat-strip` / `vnx-stat`, ngăn nhau bằng vạch mảnh, dùng typography và spacing sẵn có.
- Desktop: biểu đồ trong vùng nền trắng bên trái; bảng thiết lập 360px bên phải. Tiêu đề, tổng tiền góp và các tùy chọn biểu đồ nằm cùng vùng biểu đồ.
- Biểu mẫu hai cột gọn hơn, nút So sánh toàn chiều ngang; giả định nâng cao thu gọn bằng details và đường phân cách mảnh.
- Màn hình nhỏ xếp dọc, thiết lập trước biểu đồ; bảng nâng cao cuộn trong vùng riêng. Không thêm CSS toàn cục, thư viện, ảnh hoặc font.

Chỉ đổi JSX/bố cục/class và lời giới thiệu ngắn. Giữ nguyên engine, dữ liệu, mặc định, phí, dòng tiền, kỳ hạn, tính toán Worker, cơ chế lỗi/thử lại và lazy loading. Các nhãn truy cập của trường nhập, biểu đồ, kết quả giữ nguyên.

Kiểm chứng: build TypeScript/Vite thành công; browser comparison qua toàn bộ kết quả tham chiếu, tiền góp, lãi 0, kỳ giảm, tỷ trọng sai rồi sửa và dữ liệu lỗi rồi tải lại. Lazy browser qua chín tab trên preview. Kiểm tra hình học bố cục: thiết lập ở phải biểu đồ trên desktop, ở trước biểu đồ trên mobile; wrapper không viền, 390px không tràn ngang; đã xem screenshot sáng/tối và mobile. Không thêm test tính toán vì công thức không đổi.

GitNexus impact InvestmentComparison LOW, 1 caller/1 process aggregate; index còn ghi cạnh TaaTab của bản trước, đã đối chiếu trực tiếp nơi gọi thực là InvestmentComparisonTab. Không đổi symbol/tính toán. Không commit vì working tree chứa nhiều thay đổi từ các đợt trước.

Triển khai chỉ frontend: image `equifolio-comparison-redesign-frontend:20261027`, rollback `equifolio-tabs-reorg-frontend:20261027`. Backend giữ nguyên. Override riêng `~/.local/state/equifolio-comparison-redesign-rollout/override.json`.

Browser comparison và kiểm tra bố cục đã chạy lại trên production cổng 80: đều qua. Screenshot giao diện tối chờ hết transition màu trước khi chụp. Bằng chứng: `comparison-redesign-evidence/`.
