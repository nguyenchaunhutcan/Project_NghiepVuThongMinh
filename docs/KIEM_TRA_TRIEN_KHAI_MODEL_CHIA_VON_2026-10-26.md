# Kiểm tra khả năng triển khai model xếp hạng vào chia vốn — 26/10/2026

## Quyết định

**Chưa triển khai.** Xếp hạng là một dạng đầu vào phù hợp về mặt thiết kế cho chọn mã, nhưng model này chưa chứng minh được lợi thế đủ tin cậy để quyết định tỷ trọng. Cách diễn đạt “phù hợp để chia vốn” trước đó cần hiểu là phù hợp với loại bài toán, không phải đã đạt chất lượng vận hành.

## Kiểm tra lại kết quả

- Xác minh 71 checksum artifact, 32 nguồn dữ liệu raw, hash source và lựa chọn khóa trước evaluation. Không đổi model thắng sau khi xem evaluation.
- Tất cả ranh giới train đều có label_end trước boundary; so sánh trên cùng cohort.
- Bản chọn từ validation là excess_regression. Top5 vượt nhóm trung bình 0,90 điểm %/20 phiên trước phí; momentum đơn giản đạt 1,38 điểm %. Cả ba quality gate đăng ký trước đều không đạt. CI95% IC và excess return vẫn đi qua 0.
- Thêm chẩn đoán 39 kỳ nắm giữ không chồng lấn theo calendar VN-Index, chọn ngày đầu tiên có tín hiệu rồi cách tối thiểu 20 phiên; không dò ngày xuất phát tối ưu. Vào giá mở cửa phiên kế tiếp, thoát giá đóng cửa t+20, chia đều top5, tối đa 20% phần cổ phiếu mỗi mã.
- Phí theo giả định hiện có trong code dự án: mua/bán 0,1% mỗi chiều, thuế bán 0,1%; thêm trượt giá giả định 0,1% mỗi chiều. Đây không phải xác nhận biểu phí/thuế áp dụng ngoài thực tế.

| Cách chọn | Lợi suất ròng trung bình mỗi kỳ 20 phiên |
| --- | --- |
| Model top5 | 1.99% |
| Momentum top5 | 2.14% |
| Chia đều các mã có mẫu | 0.92% |

Model cao hơn chia đều trong chẩn đoán này, nhưng thấp hơn momentum. **Không coi bảng này là backtest triển khai hợp lệ:** tập mã được lấy từ các mẫu có nhãn tương lai hợp lệ; thời điểm phát dự báo không biết trước tập đó. Giá điều chỉnh cổ tức/chia tách chưa xác minh. Chưa xét lô 100, T+ thanh toán, giới hạn thanh khoản, giá trần/sàn và khả năng khớp. Không dùng lợi nhuận tích lũy của chẩn đoán này để quảng bá hay quyết định phát hành. Drawdown lưu trong JSON chỉ đo ở cuối mỗi kỳ, bỏ qua biến động trong kỳ.

## Kiểm tra luồng web

[EquityInstrumentPlanner.java](../backend/src/main/java/com/equifolio/optimizer/EquityInstrumentPlanner.java) hiện chia phần vốn cổ phiếu riêng lẻ theo tỷ lệ giá trị các mã đang giữ; ETF theo lựa chọn của người dùng. Điểm từ thí nghiệm xếp hạng mới chưa nối vào hàm targets. Thay model không tự tạo được cơ chế chia vốn đúng.

Giao diện có bảng điểm model, nhưng bảng điểm và tỷ trọng mua là hai bước riêng. Không được thay file model rồi mặc định điểm cao chuyển thành tỷ trọng lớn. Cần thiết kế giới hạn tỷ trọng, đa dạng ngành, số mã, xử lý thiếu dữ liệu và kiểm định việc chuyển điểm thành tỷ trọng.

## Điều kiện trước khi đưa vào chia vốn

1. Dựng tập mã có thể biết tại thời điểm phát tín hiệu, lưu cả các dự báo sau này thiếu giá/không giao dịch; quy tắc xử lý phải chốt trước, không loại theo kết quả tương lai.
2. Xác minh điều chỉnh giá và corporate actions, đánh giá tiến tới trên nhãn chưa từng xem.
3. Kiểm tra mô phỏng lô 100, tiền mặt, thanh toán, thanh khoản, phí/thuế; đối chiếu ít nhất với chia đều và momentum trên cùng tập.
4. Chỉ nối vào kế hoạch gợi ý sau khi đạt tiêu chí; người dùng vẫn xác nhận kế hoạch trước giao dịch.

## Artifact và phạm vi

- [Mã kiểm tra](../ml/review_stock_ranking_deployment_20261026.py).
- [Review JSON](../ml/reports/stock_cross_section_deployment_review_20261026/review.json), [39 kỳ và từng nhóm mã](../ml/reports/stock_cross_section_deployment_review_20261026/nonoverlap_diagnostic.csv).
- [Báo cáo thí nghiệm gốc](KET_QUA_XEP_HANG_SUC_MANH_TUONG_DOI_2026-10-26.md).
- 42 file bảo vệ model thị trường/optimizer giữ nguyên SHA256. Không thay ONNX, backend, frontend hay cron; không phát sinh giao dịch. Không phải đang chờ duyệt triển khai: kết luận kiểm tra hiện tại là chưa đạt.
