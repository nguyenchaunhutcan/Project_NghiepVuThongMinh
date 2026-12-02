# Bảng tổng hợp ba kỳ hạn T20, T60, T120

> Có bản cải thiện mới, giữ nguyên T20: [bảng cũ/mới](BANG_T20_T60_T120_CAI_THIEN.md) và [gói server mới](deployment/vnindex_multihorizon_robust_20261111.zip). Các số T60/T120 bên dưới thuộc lần train đầu để đối chiếu.

Cập nhật ngày 11/11/2026. Giữ nguyên model T20 cũ; bảng này chỉ tổng hợp các bản hiện có, không train lại hay thay trọng số T20.

| Nội dung | T20 | T60 | T120 |
|---|---|---|---|
| Khoảng dự báo | 20 phiên, khoảng 1 tháng | 60 phiên, khoảng 3 tháng | 120 phiên, khoảng 6 tháng |
| Lợi suất dùng tạo nhãn | `ln(Close[t+20]/Close[t])` | `ln(Close[t+60]/Close[t])` | `ln(Close[t+120]/Close[t])` |
| Ngưỡng chia nhãn | `std20 × sqrt(20)` | `std20 × sqrt(60)` | `std20 × sqrt(120)` |
| Ba lớp đầu ra | Giảm / đi ngang / tăng | Giảm / đi ngang / tăng | Giảm / đi ngang / tăng |
| Đầu vào của ONNX | 267 đặc trưng + sigma T20 + state riêng | 267 đặc trưng + sigma T60 + state riêng | 267 đặc trưng + sigma T120 + state riêng |
| Model trong gói | Bản ONNX cũ, sao chép nguyên byte | Bản tổ hợp train riêng theo nhãn T60 | Bản tổ hợp train riêng theo nhãn T120 |
| Mean Macro-F1 2022–2026 | **60,33% của benchmark T20 lịch sử; chưa xác nhận cho đúng ONNX này** | **30,38%** | **19,32%** |
| Pooled Macro-F1 | **64,68% của benchmark T20 lịch sử; chưa xác nhận cho đúng ONNX này** | **32,55%** | **22,12%** |
| Số phiên test của hai bản mới | Không đánh giá lại ONNX T20 trong lần này | 1.139 | 1.079 |
| Số mẫu đủ nhãn dùng fit ONNX cuối | 5.108 theo contract cũ | 5.068 | 5.008 |
| Ngày dữ liệu cuối của bản fit | 28/10/2026 | 28/10/2026 | 28/10/2026 |
| Phiên gốc cuối đủ nhãn để train | 30/09/2026 | 31/07/2026 | 08/05/2026 |
| Trạng thái | Giữ nguyên; ONNX chạy được, chưa tái đánh giá điểm ngoài mẫu đúng graph | Đã train/test, chất lượng còn thấp | Đã train/test, pooled thấp hơn baseline 26,32% |
| File trong gói server | `models/T20/model.onnx` | `models/T60/model.onnx` | `models/T120/model.onnx` |

`std20` là độ lệch chuẩn mẫu của 20 lợi suất log ngày gần nhất, không phải giá sau 20 phiên. Nhãn giảm khi lợi suất tương lai nhỏ hơn ngưỡng âm, tăng khi lớn hơn ngưỡng dương, còn lại là đi ngang. T là số phiên giao dịch, không phải ngày lịch.

## Giới hạn khi so sánh điểm

Benchmark T20 lịch sử và hai bản mới không có cấu hình hoàn toàn giống nhau. Benchmark T20 dùng nhánh XGBoost và các gate R1–R3; hai bản mới dựa trên recipe exporter LightGBM + KNN, chọn cấu hình bằng validation riêng và tắt các gate đó. Số ngày test cũng khác nhau vì T60/T120 cần nhiều giá tương lai hơn để có nhãn thật. Không dùng bảng này để kết luận riêng tác động của việc tăng kỳ hạn.

Mean là trung bình Macro-F1 của năm năm; pooled là tính F1 trên toàn bộ dự đoán ghép. Điểm T60/T120 thuộc các fold train lại trước mỗi năm test, không phải điểm của file fit cuối chạy trên dữ liệu đã học.

## Giữ nguyên T20

File gốc: [model.onnx](artifacts/vnindex_ultra_v3_onnx_20261108_deploy/model.onnx).

Bản sao trong gói: [models/T20/model.onnx](deployment/vnindex_multihorizon_20261111/models/T20/model.onnx).

Đã đối chiếu hai file có cùng SHA-256:

```text
b2789e006f3af880974c0b1de0acf0ab708a6e92b54937e9af8853e111d6c305
```

## File sử dụng

- [Gói ZIP chứa đủ ba kỳ hạn](deployment/vnindex_multihorizon_20261111.zip).
- [Hướng dẫn server và cách gọi từng kỳ hạn](deployment/vnindex_multihorizon_20261111/README.md).
- [Báo cáo chi tiết T60/T120, tham số và từng năm](reports/multihorizon_ensemble_20261111/REPORT.md).
- [Script train T60/T120 riêng](train_vnindex_long_horizons.py).

Ứng dụng chọn kỳ hạn 20/60/120 để gọi đúng file. Phải truyền sigma đúng kỳ hạn và lưu trạng thái riêng; không đổi sigma trên một model T20 để biến thành T60/T120.
