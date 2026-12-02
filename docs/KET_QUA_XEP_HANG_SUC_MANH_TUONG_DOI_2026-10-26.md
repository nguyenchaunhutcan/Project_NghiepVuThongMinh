# Đổi bài toán: xếp hạng sức mạnh tương đối từng mã — 26/10/2026

## Kết quả và quyết định

Đã chạy thật **LambdaRank, hồi quy thứ hạng và hồi quy lợi suất vượt trung bình nhóm**, trên dữ liệu OHLCV dài đã lưu. Đây là thay mục tiêu học: so mã với các mã khác cùng ngày, không buộc dự đoán tăng/đi ngang/giảm. Bản được chọn từ validation là **excess_regression**, được khóa trước evaluation.

Trong evaluation, top 5 vượt trung bình nhóm **0.90 điểm phần trăm/20 phiên**, nhưng momentum đơn giản đạt **1.38 điểm %**. Cả ba điều kiện chất lượng đều chưa đạt; các khoảng bất định quan trọng còn chứa 0. **Có tín hiệu tương đối dương nhưng chưa chứng minh model tốt hơn cách đơn giản; không triển khai.**

## Khác cách cũ ở đâu?

Cách cũ học dấu/độ lớn lợi suất từng mã. Với tín hiệu yếu, hồi quy MSE dễ kéo đầu ra về gần 0; LSTM/GRU đã rơi hoàn toàn vào lớp đi ngang khi dùng ngưỡng ±sigma. Cách mới không dùng lớp đi ngang:

- **LambdaRank:** các mã trong cùng ngày là một nhóm, học thứ tự trực tiếp với relevance 0–4 từ lợi suất tương lai. Tập trung thứ tự đầu bảng, không xuất xác suất tăng.
- **Rank regression:** hồi quy percentile lợi suất trong nhóm cùng ngày, làm đối chứng cho objective xếp hạng.
- **Excess regression:** học `return_mã_20 - trung_bình_return_nhóm_20`, rồi xếp các mã bằng dự báo này.

Repo đã có rank-regression trong equity_v3. Không coi xếp hạng là ý tưởng chưa từng thử; điểm mới của vòng này là objective LambdaRank trực tiếp, dữ liệu OHLCV dài hơn, cùng cohort 71 feature, đối chiếu rõ với momentum và bootstrap cặp theo ngày.

**Mã đứng đầu vẫn có thể giảm giá.** Ví dụ nhóm giảm trung bình 10%, mã giảm 4% vẫn mạnh hơn nhóm 6 điểm %. Model này giúp chọn mã trong phần vốn cổ phiếu; không tự quyết định tăng tỷ trọng cổ phiếu toàn danh mục. Model xu hướng VN-Index đang chạy giữ nguyên.

## Cấu hình đã khóa

- 71 feature quá khứ: momentum, biến động, sức mạnh tương đối, khối lượng, nến và chỉ báo xu hướng; không đưa giá tuyệt đối vào learner, không có lãi suất giả.
- Tối thiểu 10 mã đủ mẫu mỗi ngày. Cùng cohort cho ba model và ba đối chứng: momentum 20 phiên, đảo chiều 5 phiên, biến động thấp.
- Train ba năm gần nhất, refit mỗi sáu tháng. Chỉ dùng `label_end < boundary`; không chia ngẫu nhiên các ngày train/test.
- 100 cây, 7 lá, depth 3, learning rate 0,035, min leaf 100, L2=20, seed=42. Không dò thêm tham số theo evaluation.
- Chọn model theo rank IC validation 2019–2022. Khóa **excess_regression** và đối chứng **momentum** trước evaluation 2023–2026. Không chọn lại LambdaRank vì thấy evaluation IC cao hơn.
- Evaluation có **21,450 mẫu mã/ngày**, **770 ngày**, từ **2023-08-21** tới **2026-09-25**.

## Bảng đối chiếu

| Cách | IC validation | IC evaluation | Top5 vượt nhóm (điểm %) | Top5 lợi suất tuyệt đối (%) | Top5−Bottom5 (điểm %) |
| --- | --- | --- | --- | --- | --- |
| lambdarank | 0.0160 | 0.0601 | 0.59 | 2.15 | 1.54 |
| rank_regression | 0.0172 | 0.0347 | 0.53 | 2.09 | 1.00 |
| excess_regression | 0.0526 | 0.0345 | 0.90 | 2.46 | 1.32 |
| momentum | 0.0085 | 0.0230 | 1.38 | 2.94 | 1.56 |
| reversal | -0.0212 | -0.0158 | -0.14 | 1.42 | -1.09 |
| low_volatility | -0.0073 | 0.0069 | -0.08 | 1.48 | -0.59 |

Các giá trị return là trung bình lợi suất tiến tới 20 phiên của các nhóm lập ở mỗi ngày, **chồng lấn nhau, trước phí**. Không phải lợi nhuận tài khoản hằng tháng, không nhân 12 để quy đổi năm, không phải NAV hay backtest đặt lệnh. Chênh Top5−Bottom5 chỉ là metric phân biệt, không giả định có thể bán khống.

| Năm | Ngày | IC bản đã chọn | Top5 vượt nhóm (điểm %) |
| --- | --- | --- | --- |
| 2023 | 93 | 0.1236 | 0.85 |
| 2024 | 249 | 0.0871 | 2.37 |
| 2025 | 249 | -0.0694 | -0.34 |
| 2026 | 179 | 0.0596 | 0.59 |

| Khối ngày | CI95% IC | CI95% Top5 vượt nhóm (điểm %) | CI95% chênh IC so momentum |
| --- | --- | --- | --- |
| 20 | [-0.0221, 0.0928] | [-0.083, 1.866] | [-0.0695, 0.0922] |
| 60 | [-0.0431, 0.1029] | [-0.011, 1.802] | [-0.1067, 0.1206] |

| Điều kiện | Kết quả |
| --- | --- |
| positive_ic_both_ci | Không đạt |
| positive_top_excess_both_ci | Không đạt |
| beats_locked_baseline_paired_ic | Không đạt |

## Đọc các con số

- **Rank IC:** tương quan Spearman giữa thứ tự dự báo và thứ tự lợi suất thật trong cùng ngày; lấy trung bình các ngày. Khoảng −1 đến +1. Gần 0 là ít khả năng phân biệt, dương là đúng chiều. Không phải xác suất, không đổi sang “độ chính xác %”.
- **Top5 vượt nhóm:** lợi suất trung bình 5 mã điểm cao nhất trừ lợi suất trung bình toàn bộ mã đủ mẫu cùng ngày. Dương là vượt nhóm; không đồng nghĩa giá tăng hay thắng VN-Index.
- **CI95%:** bootstrap vòng 1.000 lần theo khối 20/60 ngày có mẫu, giữ mọi mã cùng ngày cùng nhau. Khoảng chứa 0 nghĩa là chưa có bằng chứng rõ về lợi thế. Bootstrap này cũng không sửa được chất lượng nguồn hay thiên lệch chọn mẫu.

## Giới hạn quan trọng

1. Lịch sử evaluation đã được xem qua nhiều vòng; đây là nghiên cứu hồi cứu, không phải kết quả trên tập mù mới.
2. Cổ phiếu thuộc rổ 30 mã hiện tại gây thiên lệch sống sót. Từng mã chỉ có dữ liệu từ thời điểm nguồn có; không tuyên bố tất cả đều có OHLCV từ 2006.
3. Nguồn điều chỉnh chia tách/cổ tức chưa được xác minh đầy đủ. Không tự bù chỗ trống hay tạo lịch sử trước IPO.
4. **Tập mã mỗi ngày được lọc theo việc nhãn tương lai hợp lệ**, nên chưa tái hiện đúng tập ứng viên biết được tại thời điểm phát dự báo. Đây là thiên lệch của tập đánh giá cần sửa trước một kiểm định đầu tư thực tế. Feature không dùng rank tương lai; rank chỉ dùng làm nhãn train.
5. Chưa có kiểm định tiến tới, kiểm chứng phí/thuế/thanh khoản/quay vòng. Chưa có dữ liệu lãi suất tiền gửi hay tài chính doanh nghiệp có ngày công bố đủ tin cậy để đưa vào vòng này.

## Mã nguồn và xác minh

- [Trainer độc lập](../ml/train_stock_cross_section_20261026.py), [2 kiểm thử](../ml/test_stock_cross_section_20261026.py): đã pass. Kiểm tra thứ tự hoàn hảo/đảo ngược, thị trường giảm đồng loạt không biến relative strength thành dự báo tăng, điểm hằng và bootstrap.
- [Protocol](../ml/reports/stock_cross_section_20261026/protocol.json), [kết quả đầy đủ theo năm](../ml/reports/stock_cross_section_20261026/report.json), [lựa chọn khóa trước evaluation](../ml/reports/stock_cross_section_20261026/locked_before_evaluation.json).
- Dự báo OOS từng mã, metric từng ngày, ranh giới train và các model tree đều lưu ở [thư mục kết quả](../ml/reports/stock_cross_section_20261026/).
- Đã xác minh **71 checksum artifact**, hash mã nguồn/snapshot, cohort giống nhau và nhãn train kết thúc trước boundary. **42 file bảo vệ model thị trường/optimizer không đổi hash**. Không thay ONNX/web/cron.

## Ý nghĩa cho hướng phát triển

Vòng này loại được sự phụ thuộc vào lớp trung tính trong cách chấm, nhưng chưa tạo lợi thế đủ rõ. Không lấy việc luôn có top 5 làm bằng chứng model biết dự báo. Bước có giá trị tiếp theo là làm sạch điều chỉnh giá và tạo đánh giá theo tập mã biết tại ngày phát tín hiệu, rồi tích lũy dự báo tiến tới. Không nên tiếp tục đổi model và chọn theo cùng lịch sử đã xem.
