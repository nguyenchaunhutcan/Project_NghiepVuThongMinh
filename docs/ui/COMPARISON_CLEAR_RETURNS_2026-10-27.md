# So sánh: vốn, thời gian và lợi suất năm hóa

Đưa tổng vốn thực góp và thời gian đầu tư lên đầu trang; ghi ngày bắt đầu/kết thúc. Có góp hàng tháng thì hiển thị thêm vốn đầu và mức góp. Ba phương án hiện tiền nhận về, lãi/lỗ, annualGrowth (%/năm) và mức giảm sâu nhất. Đưa kỳ hạn/rút trước hạn, TWR, thời gian hồi phục và chênh lệch ngân hàng vào details. Rút gọn chú thích biểu đồ và tiêu đề thiết lập.

Không thay engine, worker, dữ liệu, giả định phí hoặc công thức TWR. Lợi suất năm hóa lấy trực tiếp annualGrowth; không lấy lãi/vốn rồi chia số năm, không coi tiền góp là lợi nhuận. Dùng số liệu lịch sử, không dự báo hay cam kết lợi nhuận tương lai.

GitNexus impact InvestmentComparison LOW, 1 caller InvestmentComparisonTab. TypeScript compile thành công. Kiểm tra đúng màn hình này: worker tính xong, 3 số năm hóa hiển thị, không lỗi JavaScript, 390px không tràn ngang. Ví dụ mặc định 100 triệu trong 6 năm 3 tháng: ETF cuối kỳ 246.936.783 đ, lãi 146.936.783 đ, năm hóa 15,47%. Không tạo/sửa giao dịch hoặc tài khoản.

Triển khai frontend equifolio-comparison-summary-frontend:20261027, backend giữ nguyên. ops/ui/refresh-comparison.cjs biên dịch riêng view vào artifact rollback; restore-journey.cjs giữ hướng dẫn đã sửa và tạo module graph có hash cả dependencies để tránh dùng cache cũ.
