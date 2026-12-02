# Dọn gọn luồng tối ưu danh mục — 24/10/2026

## Thay đổi

- Tối ưu danh mục chỉ giữ luồng đánh giá từng cổ phiếu, ETF và chia phần vốn cổ phiếu. Gỡ nhóm công cụ cũ và form tối ưu lịch sử trùng lặp.
- Gỡ mô phỏng hệ số λ với tham số giả định và nút lưu có thể tạo câu trả lời khảo sát thay người dùng. Khẩu vị đầu tư chỉ sửa qua Khảo sát.
- Chuyển chi tiết hiệu suất và dòng tiền về Tổng quan, mở khi cần.
- Chuyển mục tiêu tích lũy về Sổ tiết kiệm. Giữ thêm, sửa, xóa, tính số tiền cần góp và tiến độ. Vốn dành riêng là số người dùng khai báo; không tự chuyển tiền trong ví.
- Chuyển lưu và tìm tài liệu cá nhân về Cố vấn, cạnh phần Trò chuyện. URL nguồn chỉ là thông tin tham chiếu, không tự tải trang.
- Tách trạng thái model và báo cáo kiểm chứng cũ sang `/research.html`, yêu cầu đăng nhập. Đây là màn đọc dữ liệu nghiên cứu, chưa có phân quyền quản trị riêng. Báo cáo cũ không đại diện cho chất lượng model thị trường hiện chạy hoặc model từng mã.

## Kiểm tra

- TypeScript/Vite build thành công. 11 kiểm tra UI và 3 kiểm tra bảo mật frontend qua.
- Chromium kiểm tra mục tiêu thêm, sửa, xóa và payload số; lỗi tải danh sách sau khi lưu không tạo mục tiêu trùng.
- Kiểm tra lỗi lưu tài liệu giữ nguyên nội dung, tìm tài liệu và trò chuyện.
- Kiểm tra trang nghiên cứu yêu cầu đăng nhập, tải lỗi có thể thử lại, chỉ gọi GET; luồng chính không tải chẩn đoán model và không ghi kết quả khảo sát.
- Không có lỗi JavaScript; kiểm tra màn hình 390px không tràn ngang.
- Browser test: `frontend/tests/navigation-cleanup.browser.cjs`, dùng `playwright-core` và Chromium. Biến cấu hình: `PLAYWRIGHT_MODULE`, `CHROMIUM_PATH`, `CLEANUP_UI_URL`, `SCREENSHOT_DIR`. API được mock trong test để không ghi dữ liệu thật.

Đã triển khai riêng frontend bằng `docker compose up -d --build --no-deps frontend`. Trang chính và `/research.html` trả HTTP 200 với bundle riêng; HTML không cache. Nginx kiểm tra cấu hình thành công, cả bốn service đang chạy.

Đối chiếu 45 checksum của model, mã optimizer, cấu hình và snapshot xếp hạng đều không đổi trong đợt này. ID, image và thời điểm khởi động backend không đổi; không restart backend.

## Rút gọn Phân bổ tài sản

- Hiển thị 1 tháng, 3 tháng, 6 tháng; vẫn gửi 20, 60, 120 phiên cho API. Ghi chú số phiên chỉ xuất hiện một lần. Tên kỳ hạn trong tín hiệu ở Tổng quan và Thị trường cũng đổi theo.
- Bỏ hướng dẫn chọn lặp, mô tả dài và bốn cột tài sản nhắc lại bảng so sánh.
- Giữ một tín hiệu tóm tắt; điểm chi tiết, ngày dữ liệu và giới hạn kiểm định nằm trong mục Chi tiết dự báo.
- Lý do từng lệnh mở qua Xem lý do; giữ số tiền, phí, thuế và bước xác nhận hiện có.
- Kiểm tra trình duyệt tại `frontend/tests/allocation-display.browser.cjs`, API mock để không thay đổi tài khoản thật.

Build TypeScript/Vite và browser test kỳ hạn qua; đã xem ảnh desktop và mobile 390px. Kiểm tra không có lỗi JavaScript, payload kỳ hạn đúng và không ghi API ngoài thay đổi lựa chọn phân bổ trong fixture. Đã triển khai riêng frontend; 45 checksum được bảo vệ và runtime backend vẫn giữ nguyên.

## Rút gọn kết quả đầu tư

- Phần Tổng quan giữ ba chỉ số: Tăng trưởng danh mục, Tăng trưởng bình quân năm, Mức sụt giảm lớn nhất. Gỡ biến động năm, XIRR và Sharpe khỏi phần này.
- Các chỉ số dùng cùng chuỗi lợi suất đã điều chỉnh nạp/rút và cùng kỳ với biểu đồ; bỏ yêu cầu `/research/performance` riêng vốn tính toàn bộ lịch sử. Giá trị không dựa trên số dư NAV chưa điều chỉnh vốn. API biểu đồ đã làm tròn lợi suất đến hai chữ số thập phân nên các phép tính giữ giới hạn độ chính xác của nguồn đó.
- Tăng trưởng năm quy đổi theo lãi kép với 365,25 ngày; sụt giảm đo từ đỉnh của chuỗi lợi suất trong kỳ. Không có đủ hai điểm hoặc dữ liệu không hợp lệ thì không tạo số thay thế.
- Chỉ hiển thị phần kết quả cùng biểu đồ, tránh dùng kỳ cũ khi thu gọn hoặc đổi bộ lọc. Dòng ngày chỉ còn kỳ xem, Giá ngày và Chưa chốt nếu dữ liệu chưa chốt; bỏ giờ cập nhật và mô tả dài.
- Build TypeScript/Vite qua. 14 kiểm tra UI và 3 kiểm tra bảo mật frontend qua. Browser test `frontend/tests/period-performance.browser.cjs` kiểm tra ba chỉ số, đổi kỳ, bỏ API cũ, dòng ngày ngắn, màn 390px và không có lỗi JavaScript.

## Đồng bộ tên chế độ trên Tổng quan

Gỡ chữ SAA/TAA khỏi phần phân bổ và trạng thái trên Tổng quan. Dùng Giữ phân bổ dài hạn và Theo tín hiệu thị trường như màn Phân bổ tài sản. Dòng so sánh đổi thành Đang nắm giữ / mục tiêu, nút sửa ghi rõ Chỉnh tỷ trọng dài hạn. Thanh tỷ trọng ưu tiên `targetAllocations` đang áp dụng; nếu thiếu mới lấy mục tiêu dự phòng theo đúng chế độ, không ưu tiên cố định `taaTargets`. Browser test `frontend/tests/overview-allocation.browser.cjs` kiểm tra hai chế độ, mục tiêu dài hạn khi trường mục tiêu chung thiếu, và không có lỗi JavaScript.
