# Thử nghiệm LSTM/GRU và tổ hợp theo bài báo — 26/10/2026

## Kết luận thực nghiệm

Đã tải PDF đầy đủ và train thật Ridge, XGBoost, LSTM, GRU, cùng hai tổ hợp cố định. Bản được chọn trước evaluation là **gru**, theo balanced accuracy hai hướng trên validation. Validation: **51.00%**; evaluation: **46.93%**. Accuracy hướng: **46.75%**, trong khi luôn đoán tăng đạt **52.60%** trên cùng tập. Không triển khai hay thay model đang chạy.

## Bài báo và mức độ áp dụng

Nguồn chính: [PDF nhà xuất bản IJSR](https://www.ijsr.net/archive/v15i1/SR26108235429.pdf), DOI `10.21275/SR26108235429`. [PDF đã lưu trong repo](../ml/references/stock_market_trends_399693888/Machine_Learning_Models_for_Predicting_Stock_Market_Trends.pdf).

Đây là thử nghiệm lấy cảm hứng từ bài, **không phải tái lập kết quả gốc**. Tài liệu không cung cấp đủ bộ mã/dải ngày, mã nguồn và cấu hình mạng để tái lập chính xác. Con số 96,41% được nhắc trong bài không phải kết quả thu được trên dữ liệu Việt Nam ở đây. Cấu hình dưới đây do dự án lựa chọn và khóa trước evaluation.

## Dữ liệu và cách train

- 58,015 mẫu có chuỗi hợp lệ, 30 mã; tensor `[58015, 20, 13]`. Evaluation: 20,842 mẫu, 2023-09-19 → 2026-09-25.
- Mỗi đầu vào là 20 phiên thực theo calendar gốc × 13 feature: log-return 1 phiên, return 5/20, biến động 20, RSI14, MACD/giá, histogram MACD/giá, vị trí Bollinger, biên độ trong ngày chuẩn hóa, vị trí đóng cửa, thân nến chuẩn hóa, log khối lượng so trung bình 60, sức mạnh tương đối 20. Không nối tắt qua ngày thiếu dữ liệu.
- **Không đưa giá tuyệt đối vào learner.** Đích là log-return 20 phiên chia biến động 20 phiên đã biết tại ngày dự báo. Giá hiện tại chỉ dùng để dựng lại giá tương lai phục vụ metric: `P_hat=P_t*exp(z_hat*sigma_t)`.
- Tất cả họ dùng train ba năm, cập nhật mỗi sáu tháng; chỉ lấy nhãn đã kết thúc trước ngày train. Ridge/XGB nhận cùng 20×13 feature được trải phẳng; RNN nhận chuỗi. Không so trực tiếp với vòng cập nhật theo quý có cohort khác.
- MinMax fit trên train, không fit tương lai, không clip giá trị vượt 0–1. LSTM/GRU một tầng, hidden=16, AdamW lr=0,001, weight decay=0,001, batch=512, tối đa 25 epoch, patience=4, gradient clip=1.
- Chọn số epoch bằng 126 phiên kết thúc tại ngày train có dữ liệu gần nhất; purge các nhãn train cắt sang khoảng đó. Sau đó khởi tạo mạng mới, train lại trên toàn bộ phần quá khứ đã đủ nhãn với số epoch đã chọn. Validation/evaluation không được dùng để early stop.
- XGBoost 120 cây, depth=3; Ridge alpha=100. Hai tổ hợp là trung bình 50/50 dự báo z của XGB+LSTM và LSTM+GRU, không dùng stacking in-sample.
- Validation 2019–2022 để chọn họ theo balanced accuracy hướng rồi RMSE return; khóa lựa chọn trước evaluation. Không đổi người thắng theo bảng evaluation.

## Sửa lỗi khoảng thiếu dữ liệu

Lần đầu dừng đúng kiểm tra khi 126 phiên trước boundary 2023 rơi vào khoảng thiếu dữ liệu, làm inner-validation rỗng. [Lần lỗi và trace được giữ nguyên](../ml/reports/stock_paper_sequences_20261026/failure_manifest.json). Bản v2 neo cửa sổ vào ngày cuối thực sự có dữ liệu train:

```python
# V1: có thể lấy toàn ngày nằm trong khoảng thiếu nguồn
position = calendar.searchsorted(boundary)
# V2: lấy phần cuối của dữ liệu quá khứ thực sự có sẵn
position = calendar.searchsorted(train.date.max(), side="right")
inner_boundary = calendar[max(0, position - 126)]
core = train.loc[train.label_end < inner_boundary]
valid = train.loc[train.date >= inner_boundary]
```

Vẫn giữ purge nhãn và không dùng tương lai. Kiểm thử hồi quy khoảng thiếu đã pass cho cả LSTM/GRU. Chạy lại tất cả các họ từ đầu ở thư mục mới, không thay tham số theo điểm evaluation.

## Kết quả đầy đủ

| Model | Balanced hướng val | Balanced hướng eval | Accuracy hướng eval | RMSE log-return | MAPE giá | F1 ba lớp |
| --- | --- | --- | --- | --- | --- | --- |
| ridge | 49.35% | 47.57% | 47.34% | 0.09835 | 6.86% | 0.2695 |
| xgboost | 48.69% | 47.22% | 47.52% | 0.09786 | 6.86% | 0.2823 |
| lstm | 50.11% | 46.48% | 46.43% | 0.09519 | 6.65% | 0.2695 |
| gru | 51.00% | 46.93% | 46.75% | 0.09456 | 6.59% | 0.2695 |
| xgb_lstm_blend | 50.12% | 46.71% | 47.02% | 0.09599 | 6.70% | 0.2764 |
| lstm_gru_blend | 50.91% | 46.13% | 45.96% | 0.09478 | 6.61% | 0.2695 |

**Vấn đề trung tính vẫn chưa được giải quyết:** LSTM, GRU và tổ hợp hai mạng đều xếp toàn bộ 20.842 mẫu vào lớp đi ngang theo ngưỡng ±1 sigma. Chúng vẫn có dự báo return mang dấu dương/âm nhỏ, nên metric hai hướng khác 50%; nhưng độ lớn không đủ vượt ngưỡng ba lớp. MSE có xu hướng kéo dự báo về trung bình khi tín hiệu yếu; đây là một giải thích phù hợp với đầu ra, chưa phải kết luận nhân quả. Không hạ ngưỡng sau khi xem kết quả để tạo thêm tín hiệu.

| Model | Dự báo giảm | Đi ngang | Tăng |
| --- | --- | --- | --- |
| ridge | 2 | 20837 | 3 |
| xgboost | 411 | 20412 | 19 |
| lstm | 0 | 20842 | 0 |
| gru | 0 | 20842 | 0 |
| xgb_lstm_blend | 141 | 20701 | 0 |
| lstm_gru_blend | 0 | 20842 | 0 |

| Đối chứng | Balanced hướng | Accuracy hướng | RMSE log-return | MAPE giá |
| --- | --- | --- | --- | --- |
| last_price | 50.00% | 47.40% | 0.09265 | 6.38% |
| past_mean_return | 47.03% | 47.10% | 0.09485 | 6.61% |

Giữ giá hiện tại (`last_price`) dự báo return bằng 0: đây là đối chứng sai số giá, không có khả năng đoán hướng hoàn hảo. Với quy tắc `return > 0`, dự báo 0 được xếp phía không tăng. Luôn đoán tăng là đối chứng accuracy riêng, không phải một model giá.

| Năm | Mẫu | Balanced hướng bản đã chọn | RMSE return |
| --- | --- | --- | --- |
| 2023 | 2072 | 53.98% | 0.07320 |
| 2024 | 6955 | 48.42% | 0.07030 |
| 2025 | 6754 | 49.98% | 0.11288 |
| 2026 | 5061 | 50.02% | 0.10408 |

| Khối | CI95% balanced hướng | CI95% lợi thế RMSE so giữ giá |
| --- | --- | --- |
| 20 | [0.42517, 0.51202] | [-0.00353, -0.00054] |
| 60 | [0.4305, 0.50787] | [-0.00316, -0.00076] |

Hai CI lợi thế RMSE đều âm hoàn toàn: GRU có sai số lớn hơn đối chứng giữ giá trong phép bootstrap này. Lợi thế RMSE dương mới là tốt hơn đối chứng; khoảng đi qua 0 chưa chứng minh cải thiện. Balanced hướng cần vượt 0,5 ổn định, không chỉ nhỉnh hơn trên điểm trung bình.

| Điều kiện | Kết quả |
| --- | --- |
| direction_beats_always_up | Không đạt |
| direction_balanced_at_least052 | Không đạt |
| return_rmse_beats_both_baselines | Không đạt |
| direction_ci_lower_above05_both_blocks | Không đạt |

### Giới hạn bắt buộc đọc

- Đây là kiểm tra **hồi cứu**, không phải kiểm định mù: các năm 2023–2026 đã được xem trong những vòng trước. Không chọn lại model vì thấy điểm evaluation đẹp hơn.
- Dùng 30 mã thuộc rổ hiện tại nên có thiên lệch sống sót; không tái tạo thành phần VN30 từng thời điểm.
- OHLCV nguồn DNSE chưa xác minh đầy đủ cơ sở điều chỉnh chia tách/cổ tức. Lịch sử chỉ số VN-Index từ 2006 không đồng nghĩa mỗi cổ phiếu có OHLCV từ 2006. Không bù dữ liệu trước IPO.
- Việc loại đường giá tương lai không hợp lệ giúp tạo nhãn sạch nhưng có thể làm lệch tập đánh giá vì tại ngày dự báo chưa biết mẫu nào sẽ bị loại. Khoảng thiếu dữ liệu làm evaluation thực tế không phủ đủ mọi ngày từ đầu 2023.
- Chưa có lịch sử lãi suất tiền gửi và báo cáo tài chính đúng thời điểm công bố đủ tin cậy trong vòng này. Không tạo dữ liệu giả để thêm feature.
- Các nhãn 20 phiên chồng lấn. Bootstrap theo khối ngày 20/60 phiên, giữ các mã cùng ngày cùng khối, giúp xét phụ thuộc nhưng không xóa các thiên lệch trên.
- Chưa đo hiệu quả sau phí, thanh khoản, quay vòng hay giao dịch thật. Chưa đủ căn cứ đưa lên web.

### Đọc metric

**Macro-F1** (0–1): trung bình F1 riêng của giảm/đi ngang/tăng, các lớp có trọng số ngang nhau. Cao hơn tốt hơn; không phải xác suất tăng hay lợi nhuận. **Balanced accuracy**: trung bình tỷ lệ bắt đúng từng lớp. Với ba lớp, đoán hằng một lớp cho mức 1/3; với hai hướng là 1/2. **Recall**: trong các trường hợp thực sự thuộc một lớp, bắt đúng bao nhiêu. **Accuracy**: tỷ lệ đúng toàn bộ mẫu, dễ bị lớp đi ngang đông áp đảo. **CI95%**: khoảng bất định ước lượng bằng bootstrap, không phải cam kết 95% dự báo đúng.

**MAE/RMSE**: sai số tuyệt đối/bình phương, thấp hơn tốt hơn; RMSE phạt mạnh các lỗi lớn. RMSE log-return đo sai số biến động tương đối, không phải đơn vị đồng. **MAPE giá** là sai số phần trăm của giá dựng lại; thấp không đồng nghĩa đoán đúng tăng/giảm hoặc giao dịch có lãi. RMSE/MAE bằng VND có trong JSON nhưng gộp nhiều mã khác thang giá nên không dùng để chọn model.

### Kiểm tra và artifact

- [Trainer v2](../ml/train_stock_paper_sequences_v2.py), [feature/sequence](../ml/stock_paper_sequences.py), [7 kiểm thử](../ml/test_stock_paper_sequences.py), [Dockerfile môi trường](../ml/Dockerfile.paper-sequence).
- 7 kiểm thử nền và [1 kiểm thử hồi quy v2](../ml/test_stock_paper_sequences_v2.py) đã pass: causal feature/chuỗi, không nén calendar thiếu, scaler train-only, checkpoint LSTM/GRU, đối chứng và bootstrap. Smoke fit cả bốn họ đã pass. Mỗi checkpoint được nạp lại và so dự báo sai số <=1e-6; XGB lưu bằng Booster native. Không chỉnh thư viện bên ngoài để vượt lỗi wrapper.
- Đã xác minh 149 checksum artifact, hash source/PDF, cùng cohort giữa các họ và ranh giới label_end trước boundary. 42 file model thị trường/optimizer giữ nguyên hash.
- [Report JSON theo năm/từng mã](../ml/reports/stock_paper_sequences_v2_20261026/report.json), [protocol/tham số](../ml/reports/stock_paper_sequences_v2_20261026/protocol.json), [coverage](../ml/reports/stock_paper_sequences_v2_20261026/coverage.csv), [model/checkpoint/scaler](../ml/reports/stock_paper_sequences_v2_20261026/models/).
- Môi trường: Python 3.11, PyTorch CPU 2.8.0, XGBoost CPU 3.1.0, seed=42, torch deterministic. Container dùng một CPU, tối đa 1,5 GB RAM. Không thay ONNX, cron, backend hay giao diện.

Kết quả này là bằng chứng thực nghiệm để loại hoặc giữ giả thuyết, không phải bảo đảm có thể dự báo thị trường. Ưu tiên bước tiếp theo là chất lượng dữ liệu và đánh giá tiến tới trên nhãn chưa từng được xem, thay vì tiếp tục tối ưu cùng các năm kiểm tra.
