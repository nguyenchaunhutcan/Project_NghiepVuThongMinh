# Kế hoạch train từng mã theo phương pháp regime — 26/10/2026

Dự kiến ban đầu cho ngày 27/10/2026; vòng đầu đã thực hiện ngày 26/10/2026 theo yêu cầu tiếp theo. Xem [báo cáo kết quả](KET_QUA_TRAIN_TUNG_MA_THEO_REGIME_2026-10-26.md). Đã chạy B0/B1/B2/D1/D2; D1/D2 không qua validation gate nên dừng E1/E2. Chưa deploy hoặc mở rộng specialist. Các tiêu chí kế hoạch bên dưới được giữ nguyên. Không thay đổi model VN-Index, tài nguyên ONNX, code optimizer hoặc lịch chạy thị trường đang dùng.

## 1. Mục tiêu

Dự báo diễn biến một mã trong 20 phiên tiếp theo bằng ba trạng thái: giảm / đi ngang / tăng, trong đó mức thay đổi được xét tương quan với độ biến động quá khứ của chính mã. Đồng thời lưu lợi suất dự báo/phân phối và điểm có dấu để đánh giá, không chỉ nhãn. Đầu ra chưa được gọi là xác suất tăng nếu chưa kiểm định calibration.

Ưu tiên kiểm tra liệu cách xác định nhãn, học phân phối lợi suất và phối hợp tín hiệu của pipeline VN-Index có chuyển được sang cổ phiếu riêng lẻ không. Không lấy nguyên trọng số model VN-Index áp cho cổ phiếu. Không hứa hiệu quả trước kết quả.

## 2. Điểm xuất phát và các file cần đọc

- `backend/src/main/resources/models/shock/contract.json`: bundle 20 phiên đang dùng có45 feature, ba lớp và trạng thái EMA.
- `ml/regime_shock_score_runtime.py`: cách kết hợp classifier, quantile, forest, magnitude, analog, shock và làm mượt. Đây là lớp phối hợp điểm, không phải toàn bộ code train.
- `ml/experiment_regime_shock_forest.py`, `ml/experiment_regime_empirical_forest.py`: học phân phối lợi suất từ rừng cây.
- Các module feature/nhãn và calibration được những file trên import: đọc truy vết đúng công thức, lịch refit và cách chọn tham số trước khi chuyển sang mã riêng.
- `ml/experiment_stock_model_zoo.py`: protocol và phép đối chứng đã chạy; không sửa để viết lại lịch sử kết quả.
- `ml/reports/stock_model_zoo_20261025/`: 9 họ model,18 cấu hình đã chấm. Naive Bayes5 năm được chọn từ validation nhưng accuracy đánh giá50,13%, recall tăng18,16%; chưa đạt. Random Forest có AUC0,546 nhưng không được chọn lại chỉ vì nhìn test.

Có file `stock_regime.onnx`/notebook cũ khác với bundle `models/shock/` mà EmbeddedRegimeService đang sử dụng. Phải xác định đúng bundle hiện hành, tránh lấy nhầm pipeline cũ chỉ vì tên file.

## 3. Dữ liệu

Bắt đầu từ cùng bộ OHLCV DNSE32 công cụ (30 cổ phiếu, VNINDEX, VN30) đã audit. Phần lớn cổ phiếu có từ2012; VN30 nguồn này có từ2020. Bộ giá từ2006 giữ nguyên để đối chiếu, không ghép giá một nguồn với khối lượng nguồn khác, không nói OHLCV phủ2006 khi không có.

Trước train:

1. Xác minh hashes, thứ tự ngày, ngày trùng, OHLC hợp lệ, volume hữu hạn/dương, thay đổi đơn vị, điểm nghi chia tách/cổ tức và khoảng ngừng giao dịch.
2. Dùng calendar thị trường nguyên vẹn. Không bỏ ngày rồi tính lại t+20, không điền khối lượng/giá để tạo giao dịch giả. Đánh dấu các nhãn có đường giá tương lai thiếu hoặc nghi sai.
3. Xuất coverage theo mã/năm, số mẫu và tỷ lệ ba lớp. Mã mới chỉ dùng từ khi đủ dữ liệu; không tạo lịch sử trước niêm yết.
4. Chốt luật cách ly dữ liệu trước khi chấm, không đổi ngưỡng vì model có điểm thấp. Nguồn giá điều chỉnh chưa xác minh đầy đủ phải ghi rõ là giới hạn nghiên cứu; không tự động đủ điều kiện production.

Chưa đưa tài chính hoặc lãi suất vào vòng đầu. Hiện chưa có lịch sử lãi suất6/12 tháng với thời điểm biết dữ liệu đủ chuẩn. Không thay bằng lãi suất năm World Bank hoặc dữ liệu hiện tại gán ngược. Tài chính cũng chưa xác minh ngày công bố, sửa đổi và mapping kỳ.

## 4. Nhãn và cách chấm — khóa trước thí nghiệm

Công thức dự kiến:

```text
r20(t) = log(Close(t+20) / Close(t))
sigma20(t) = std(log-return quá khứ 20 phiên, chỉ tới t) × sqrt(20)
z20(t) = r20(t) / sigma20(t)
```

Đọc và ghi lại chính xác quy ước std, epsilon, ngưỡng tăng/giảm của recipe VN-Index; dùng chính ngưỡng đó cho lần đối chứng đầu, không tự chọn số sau khi xem kết quả. Nếu công thức pipeline gốc khác công thức dự kiến ở trên, ghi khác biệt vào protocol trước khi chạy. Sigma chỉ tính bằng quá khứ, tuyệt đối không lấy volatility20 phiên tương lai để gán ngưỡng.

Không dùng thêm lớp đi ngang để né điểm. Báo toàn bộ confusion matrix, macro-F1, balanced accuracy ba lớp, recall từng lớp, tỷ lệ dự báo từng lớp và độ phủ nếu có abstention. Với bài toán3 lớp, balanced accuracy của luôn đoán một lớp là khoảng1/3 khi cả3 lớp hiện diện; không dùng mốc50% của bài toán nhị phân.

Giữ phép chấm nhị phân tăng/không tăng từ dấu lợi suất dự báo làm chỉ số phụ trên cùng mẫu. Nhãn đi ngang không được loại khỏi mẫu để làm đẹp phép chấm nhị phân; nếu không thể suy ra dấu từ đầu ra model thì ghi rõ chưa hỗ trợ, không tự đặt nhãn giữa thành giảm mà giấu quy ước. Không so trực tiếp accuracy ba lớp với52% nhị phân trước đây.

## 5. Feature chuyển sang từng mã

Không ép giữ nguyên số45. Lập bảng mapping từng feature của VN-Index và chỉ triển khai khi có định nghĩa/dữ liệu phù hợp:

- Chỉ báo xu hướng: RSI, MACD, Bollinger, khoảng cách MA, lợi suất nhiều kỳ.
- Nến: biên độ, vị trí đóng cửa, thân/râu nến; chuẩn hóa theo biến động quá khứ để giảm khác biệt mức giá giữa mã.
- Thanh khoản: volume tương đối, tương tác biên độ với volume; giữ các feature khối lượng đã viết nếu không trùng ý nghĩa.
- Sốc và rủi ro giảm: cú sốc hiện tại/trễ, tỷ trọng phiên giảm, downside volatility, drawdown, skew, gia tốc momentum.
- Bối cảnh: VNINDEX/VN30 và sức mạnh tương đối của mã. Các feature ETF trong recipe gốc cần mapping mới; không thay ticker rồi coi là cùng ý nghĩa. Dữ liệu VN30 thiếu trước2020 phải có cờ và cách xử lý đã chốt.

Mỗi feature phải có thời điểm biết, cửa sổ, đơn vị và quy tắc thiếu dữ liệu. Thử thay đổi dữ liệu sau t để chứng minh feature tại t không đổi. Train/scaler chỉ fit trên quá khứ.

## 6. Ma trận thử nghiệm theo từng bước

Dùng một mô hình pooled chung cho30 mã ở vòng đầu để tận dụng dữ liệu, nhưng tính các đại lượng riêng từng mã. Chưa train30 model riêng hoặc dùng ticker-ID để học thuộc mã.

| Bản | Thử điều gì? | Mục đích |
|---|---|---|
| B0 | Mốc lớp nhiều nhất chung/theo mã và quy tắc momentum, chỉ dùng train quá khứ | Đối chứng đơn giản |
| B1 | Random Forest phân loại, feature hiện có, nhãn ba lớp mới | Tách tác dụng thay nhãn |
| B2 | Cùng classifier/cùng cửa sổ, thêm nhóm feature regime | Tách tác dụng feature |
| D1 | Forest regression trên lợi suất raw và normalized; lấy phân phối mẫu ở lá | Thử cách học phân phối |
| D2 | Quantile regression với các quantile cố định | Đo bất định và xác suất khối theo ngưỡng |
| E1 | Kết hợp classifier + D1 + D2 với luật/trọng số chốt trước | Kiểm tra phối hợp |
| E2 | E1 có/không EMA nhân quả, trạng thái riêng từng mã | Kiểm tra độ ổn định và độ trễ |

So feature/ensemble phải giữ cùng cửa sổ và cùng mẫu trong từng cặp ablation. Không đổi cả feature lẫn cửa sổ rồi kết luận toàn bộ chênh lệch do feature như nhược điểm của thí nghiệm trước.

Vòng đầu chọn một cửa sổ3 năm để kiểm tra chạy đúng và giá trị từng thành phần. Sau đó chỉ thử thêm5 năm nếu đã chốt trong protocol; giới hạn số cấu hình trước khi fit. Không mở HPO lớn, không thêm kiến trúc liên tục sau mỗi lần nhìn đánh giá.

Nếu D1/D2 chưa vượt B1/B2 một cách nhất quán trên validation, dừng mở rộng ensemble; lưu kết quả thất bại. Analog và magnitude/shock specialist riêng là vòng sau, chỉ mở khi thành phần đơn giản có bằng chứng và ngân sách phù hợp. Không cần sao chép ngay toàn bộ ensemble VN-Index phức tạp.

## 7. Chia thời gian và lựa chọn

- Giai đoạn phát triển2019–2022: walk-forward có purge nhãn, dùng để so thành phần, chọn cửa sổ/trọng số/ngưỡng nếu có. Nhãn dùng để chọn phải hoàn tất trước ranh giới chọn.
- Giai đoạn2023–2026: hồi cứu để kiểm tra độ bền, đã từng xem nhiều lần, không gọi là test mù. Khóa cấu hình trước khi chấm; không đổi champion theo bảng giai đoạn này.
- Refit theo quý. Tất cả label_end của train phải trước đầu quý dự báo. Tham số calibration/fusion và dữ liệu trong lá rừng cũng phải chỉ đến từ train đã trưởng thành.
- Các dự báo mới sau khi khóa mới là kiểm chứng tiến về phía trước. Lưu timestamp phát hành, cutoff dữ liệu, phiên mục tiêu và hash model. Đợi đủ20 phiên giao dịch thật mới chấm; không bịa ngày đáo hạn bằng20 ngày lịch.

Train cuốn chiếu khác với lịch chạy inference cuối ngày: không train lại mỗi ngày. Không dùng model đã fit hết dữ liệu để tạo dự báo hồi cứu cho chính giai đoạn train.

## 8. Tiêu chí trước triển khai

Không quyết định chỉ bằng accuracy. Trước fit, ghi ngưỡng và luật chọn cụ thể vào protocol; không sửa sau khi thấy kết quả.

- So B0/B1 trên cùng mẫu và thước đo3 lớp; không lờ lớp tăng hoặc giảm. Báo macro-F1, balanced accuracy, MCC và recall3 lớp theo năm/mã.
- Với phân phối: pinball loss/độ phủ khoảng cho quantile; kiểm tra calibration nếu gọi là xác suất. Điểm quyết định không tự động là xác suất.
- Bootstrap theo khối phiên, giữ các mã cùng ngày trong cùng khối. Báo khoảng bất định, không coi hàng chục nghìn nhãn chồng lấp là độc lập.
- Kiểm tra dấu lợi suất trên toàn mẫu, hiệu quả và độ lệch từng năm, tỷ lệ đi ngang/abstention; không giấu số mẫu.
- Bất kỳ dùng làm phân bổ vốn cần một đánh giá khác có phí/thuế, turnover, giới hạn tỷ trọng, trễ khớp lệnh và tài sản thực sự giao dịch được. Phân loại tốt chưa đủ chứng minh chiến lược tốt.
- Dữ liệu nguồn chưa được xác minh, chưa có kiểm chứng mới hoặc chưa vượt đối chứng: production_eligible=false. Không xuất đè/copy model vào web.

## 9. Thứ tự làm ngày mai

1. Đọc recipe hiện hành và truy vết công thức/nhãn; ghi protocol, mapping feature, hashes và ngân sách.
2. Audit dữ liệu, dựng feature và nhãn; chạy test nhân quả/purge/calendar/EMA riêng từng mã.
3. Chạy B0/B1/B2 trước. Xuất coverage, validation, confusion matrix và runtime.
4. Chạy D1/D2 nếu bước trước hợp lệ; khóa E1/E2 từ validation nếu có lý do giữ lại.
5. Khóa lựa chọn, chấm hồi cứu, ghi cả thất bại và giới hạn. Không chọn lại từ giai đoạn chấm.
6. Viết báo cáo tiếng Việt có bảng từng mã/năm, định nghĩa metric, công thức và đoạn code quan trọng. Ghi việc nào chưa chạy, không coi tạo module là đã train.
7. Nếu đủ điều kiện mới chuẩn bị ONNX riêng và kiểm tra parity Python/Java; chưa deploy tự động. Giữ42 file market-model/optimizer cũ nguyên hash, kiểm tra lại cuối phiên.

Không hứa toàn bộ vòng phức tạp sẽ xong trong một ngày. Ưu tiên hoàn thành một so sánh hợp lệ, tái lập được trước khi mở rộng.

## 10. Sản phẩm phải lưu

Tạo thư mục lần chạy mới, không ghi đè báo cáo trước. Gồm protocol và source hashes trước fit; raw-data receipts; bảng feature; coverage/quarantine; trial results; cấu hình khóa trước đánh giá; predictions theo ngày/mã; training/calibration boundaries; metrics từng mã/năm; warnings; checksums; báo cáo tiếng Việt và trạng thái production. State EMA phải có ticker/model-version, kiểm tra reset khi đứt phiên và không dùng chung giữa mã.
