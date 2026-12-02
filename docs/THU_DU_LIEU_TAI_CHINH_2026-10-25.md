# Thử lấy dữ liệu tài chính — 25/10/2026

Đã gửi 94 yêu cầu có giới hạn tới endpoint công khai KBS: 30 mã VN30 × 3 báo cáo (KQKD, cân đối kế toán, lưu chuyển tiền tệ), trang đầu 4 mục; thêm 4 trang thử lịch sử KQKD FPT. Không cài thư viện mới, không sửa backend, frontend hoặc model.

## Kết quả thực tế

- 94/94 yêu cầu trả JSON thành công. HTTP thành công hoặc có tên dòng không đồng nghĩa có dữ liệu kỳ.
- 90/90 yêu cầu trang đầu có cả metadata kỳ và dòng báo cáo.
- 69/90 trang đầu có kỳ trùng. Không tự gộp hay chọn bản nào làm chuẩn.
- FPT trang đầu có Q2/2026, Q1/2026 và Q4/2025 trùng; trang 2 có Q4/2025 và Q3/2025. Trang 5/10/20 không có Head, dù vẫn trả các tên dòng báo cáo: không tính là lịch sử hợp lệ.
- Có ReportDate, CreatedDate, LastUpdate, DatePubDepartment trong metadata FPT. Các ngày khác nhau; chưa xác minh trường nào là thời điểm thông tin thực sự công khai. Không gán ReportDate làm ngày biết dữ liệu.
- Chưa chứng minh lấy được lịch sử tài chính từ 2006; đây chỉ là kiểm tra truy cập và cấu trúc, không phải bộ tài chính đủ để train.

## Vì sao có lãi vẫn có thể giảm giá?

Kết quả kinh doanh và lợi suất cổ phiếu tháng tới là hai đại lượng khác nhau. Ví dụ giả định doanh nghiệp tăng lợi nhuận 10% nhưng thị trường đã kỳ vọng 25%, số dương vẫn có thể đi cùng phản ứng giá âm. Không kết luận nguyên nhân giảm của FPT từ ví dụ này.

Nếu thử dữ liệu tài chính, so sánh các mô hình trên cùng ngày/mã và cùng quy trình walk-forward: (1) giá/khối lượng, (2) tài chính, (3) kết hợp. Không đặt quy tắc có lãi = dự báo tăng. Các đặc trưng có thể thử là tăng trưởng lợi nhuận/doanh thu, thay đổi biên lợi nhuận, chất lượng dòng tiền và độ cũ của báo cáo; không gọi tăng trưởng là “vượt kỳ vọng” khi chưa có dự báo đồng thuận lịch sử.

## Điều kiện còn thiếu

Xác minh mapping ValueN với Head (ID có thể lặp), đơn vị tiền và EPS khác nhau, quý riêng hay lũy kế, hợp nhất hay riêng lẻ, số liệu sửa đổi và ngày công bố thực tế. Ngân hàng/chứng khoán cần schema riêng. Không dùng số liệu mới nhất đã sửa để giả định biết từ quá khứ. Do đó training_eligible=false; chưa train thêm, chưa thay model trên web.

## Dữ liệu và tái lập

`ml/data/research/fundamental_probe_20261025/manifest.json` chứa URL từng yêu cầu, SHA256, kỳ trả về và số dòng. 94 phản hồi JSON gốc được lưu cạnh manifest. `collect_probe.py` là script thu thập độc lập, chạy bằng Python chuẩn. Nguồn cấu trúc endpoint: https://github.com/thinh-vu/vnstock/blob/main/vnstock/explorer/kbs/financial.py ; dữ liệu trực tiếp từ https://kbbuddywts.kbsec.com.vn/ . Không có dữ liệu tài khoản hoặc API key trong archive.
