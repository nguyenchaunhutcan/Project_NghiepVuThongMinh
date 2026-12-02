# Feature khối lượng và lãi suất — 25/10/2026

Đã tạo hai module nghiên cứu độc lập, chưa nối vào train hoặc runtime. Không sửa model thị trường hay pipeline V2 đã chấm. GitNexus MCP không khả dụng; không sửa symbol cũ.

## Danh sách ứng viên

32 feature V2 + 8 khối lượng + 5 lãi suất = 45 đầu vào ứng viên, chưa phải model 45 feature đã train. Các cờ readiness dùng để lọc/audit, không tính trong 45.

Khối lượng (`ml/stock_volume_features.py`): khối lượng hôm nay so trung bình 20/60 phiên; trung bình 5 so 20 phiên; trung bình 20 so 20 phiên trước; tỷ phần khối lượng phiên tăng; khối lượng có dấu theo chiều giá; giá trị giao dịch xấp xỉ so trung bình 20 phiên; Amihud 20 phiên (lợi suất tuyệt đối / giá trị xấp xỉ tính tỷ đồng). Giá trị xấp xỉ = giá đóng cửa × khối lượng, không gọi là giá trị khớp lệnh thực tế. Không suy diễn là dòng tiền chủ động hoặc nước ngoài.

Lãi suất (`ml/stock_interest_features.py`): mức gửi 6/12 tháng; thay đổi mức 12 tháng so 1/3 tháng trước theo điểm phần trăm; chênh 12 tháng − 6 tháng. Đầu vào cần chuỗi nhóm ngân hàng cố định, cùng kênh và điều kiện gửi. available_at không sớm hơn cả published_at/effective_at; ghép ngược thời gian tại cutoff UTC; không lấy tương lai hoặc nội suy. Quote quá 45 ngày mặc định bị bỏ, tham số phải chốt trước thí nghiệm. Đây là chính sách thận trọng cho chuỗi quan sát, không phải khẳng định lãi suất hết hiệu lực sau 45 ngày.

## Dữ liệu còn thiếu

Chưa có chuỗi tiền gửi 6/12 tháng lịch sử được xác minh. Tìm được tài liệu SSI Research ngày 19/03/2020 có một số mức tiền gửi tại 16/03/2020, nhưng không đủ cả nhóm/kỳ hạn và không đủ lịch sử: https://ftp2.ssi.com.vn/Customers/GDDT/Analyst_Report/Sector%20Report/Cap%20nhat%20nganh%20Ngan%20hang_2020.03.19_SSIResearch.pdf . Chưa nhập các mức này vào dataset train. World Bank FR.INR.DPST mô tả lãi suất tiền gửi tổng quát, không đồng nhất với lãi suất retail cố định 6/12 tháng: https://databank.worldbank.org/metadataglossary/world-development-indicators/series/FR.INR.DPST . Không thay thế âm thầm.

Khối lượng phải audit đơn vị/corporate actions giữa nguồn trước khi train. Module giữ NaN khi thiếu/không hợp lệ; yêu cầu calendar giao dịch nguyên vẹn, không điền giá/khối lượng vào ngày không giao dịch.

## Kiểm tra

7 unittest trên dữ liệu tổng hợp đã pass: tính nhân quả của feature khối lượng/lãi suất; dữ liệu thiếu và khối lượng 0; khối lượng cố định; thay đổi lãi suất theo điểm phần trăm; quote cũ; chặn ngày biết dữ liệu sớm hơn công bố. Dữ liệu tổng hợp chỉ trong test, không đưa vào dataset.

Lệnh: `docker run --rm -v "$PWD:/workspace" -w /workspace/ml equifolio-equity-research -m unittest test_stock_volume_features test_stock_interest_features`.

Bước tiếp: audit khối lượng, thu thập chuỗi lãi suất có nguồn và ngày biết dữ liệu, rồi ghép vào thí nghiệm walk-forward mới. Nếu lãi suất chỉ phủ đoạn ngắn, so sánh ablation trên cùng đoạn/mã và giữ riêng thí nghiệm dài hạn không có lãi suất. Chưa có kết quả chất lượng mới để tuyên bố cải thiện.
