# Model dự đoán xu hướng VNINDEX: trọng số, phương pháp train và metrics

Ngày lập báo cáo: **19/10/2026**. Số liệu được đối chiếu với bundle đã xuất, file dự đoán và báo cáo audit trong repository.

## 1. Hiện đã có bộ trọng số chưa?

**Có. Đã có bộ model đã train, lưu xuống đĩa và nạp lại để dự đoán từ đặc trưng thị trường.** Đây là một ensemble — nhiều model thành phần ghép thành một quy trình dự đoán — tên `shock_shrink_native_snapshot_v1`.

Vị trí:

```text
ml/artifacts/regime_shock_candidate_20261019T090555_259289Z/
├── contract.json             # Cấu hình, nguồn, ngày dữ liệu và trạng thái
├── checksums.json            # Hash kiểm tra các file lúc xuất
├── preview.json              # Kết quả xem thử snapshot, khởi động EMA mới
└── native/
    ├── trend.txt            # LightGBM classifier xu hướng/thông tin
    ├── risk.txt             # LightGBM classifier rủi ro
    ├── quantile_*.txt       # 90 LightGBM quantile regressors
    ├── forest_mean_*.joblib # 2 Random Forest theo lợi suất cuối kỳ
    ├── magnitude_*.joblib   # 2 Random Forest theo lợi suất và độ lớn
    ├── shock_*.joblib       # 4 Random Forest có đặc trưng shock
    ├── empirical.npz        # Lợi suất mẫu, leaf IDs, kho analog, median/IQR
    ├── bundle.json          # Schema đầu vào, danh sách model, môi trường
    └── bundle.sha256        # Hash metadata bundle
```

Tổng cộng **100 model được huấn luyện**: 2 classifier + 90 quantile regressor + 8 forest. Có **92 file LightGBM `.txt` và 8 file forest `.joblib`**. Một model chứa nhiều cây; 100 model không có nghĩa là chỉ có 100 cây.

Với mô hình cây, “trọng số” là cấu trúc cây, điều kiện chia nhánh và giá trị lá đã học, không phải một ma trận trọng số kiểu neural network. File LightGBM `.txt` là model thật, không phải báo cáo văn bản. Ngoài model, phải giữ `empirical.npz`: forest cần mẫu lợi suất trong các lá, analog cần kho trạng thái lịch sử và bộ chuẩn hóa. Chỉ sao chép các file cây sẽ chưa đủ để tái hiện thuật toán.

Đây là **bộ native Python/LightGBM/scikit-learn**. Code server đã được tích hợp qua worker Python và PostgreSQL; Java nhận score native, không cần đổi ensemble này thành một file ONNX. Cách khởi động, trạng thái TAA và giới hạn dữ liệu được ghi trong [REGIME_SERVER_VA_TAA.md](REGIME_SERVER_VA_TAA.md).

## 2. Model dự đoán điều gì và tạo nhãn như thế nào?

Đối tượng: **chỉ số VNINDEX**. Horizon: **20 phiên giao dịch tiếp theo**, không phải 20 ngày lịch hay dự báo từng cổ phiếu.

Tại phiên đóng cửa `t`, đặt:

```text
r[t]        = log(P[t] / P[t-1])
sigma_H[t]  = std(20 lợi suất log gần nhất, ddof=1) × sqrt(20)
R_future[t] = log(P[t+20] / P[t])
```

Nhãn đánh giá:

| Điều kiện | Lớp | Signal đầu ra |
|---|---|---:|
| `R_future < -sigma_H` | bearish — giảm | -1 |
| `-sigma_H <= R_future <= sigma_H` | sideway — trong vùng biến động | 0 |
| `R_future > sigma_H` | bullish — tăng | +1 |

Mã lớp nội bộ để train lần lượt là `0 / 1 / 2`; khi xuất signal sẽ trừ 1.

**Ngưỡng hiện tại là ±1 sigma, không phải cố định ±5%, cũng không phải trung bình lợi suất tăng trong quá khứ.** Sigma đo độ biến động. `sqrt(20)` là quy tắc chuẩn hóa đã chọn, không phải lời khẳng định thị trường luôn tuân theo giả định phương sai tăng tuyến tính theo thời gian.

Quy đổi sang lợi suất đơn: ngưỡng tăng là `exp(sigma_H)-1`, ngưỡng giảm là `exp(-sigma_H)-1`. Ví dụ tại snapshot **01/10/2026**, `sigma_H ≈ 0,0417673`: bullish khi lợi suất cuối 20 phiên lớn hơn khoảng **+4,27%**, bearish khi thấp hơn khoảng **−4,09%**. Hai ngưỡng thay đổi theo từng phiên. Sideway không có nghĩa giá đứng yên hoặc đường đi trong 20 phiên không có biến động mạnh.

## 3. Đầu vào và dữ liệu train

Nhóm đầu vào chính là chỉ báo từ VNINDEX, tương quan/lợi suất tương đối với ETF E1VFVN30, xu hướng dài hơn, biến động/drawdown và OHLCV. Trong nghiên cứu còn so sánh VIX và các chỉ số nhóm; cấu hình snapshot cuối chọn nhóm bổ sung **OHLCV** cho classifier trend.

| Thành phần snapshot | Số đặc trưng | Nội dung chính |
|---|---:|---|
| Trend classifier | 25 | 19 close/ETF/trend + 6 OHLCV |
| Risk classifier | 20 | 16 close/ETF + 4 risk |
| Quantile và forest thường | 19 | Close/ETF/trend |
| Shock forest | 35 | 19 đầu vào trên + 16 đặc trưng shock |
| Analog compact / full | 6 / 19 | Hai cách biểu diễn trạng thái thị trường |

Cả ensemble sử dụng **45 tên đặc trưng khác nhau**. Mỗi model chỉ nhận tập và thứ tự cột ghi trong `native/bundle.json`.

Các đặc trưng gồm RSI, MACD, Bollinger, khoảng cách đến SMA, ROC, historical volatility, drawdown, downside volatility, spread return ETF, các cú sốc lợi suất chuẩn hóa, tỷ lệ phiên giảm và mức tăng tốc momentum. OHLCV có các biến như biên độ trong phiên theo sigma, vị trí đóng cửa, thân/nến và volume tương đối.

Snapshot có mốc refit **01/10/2026**, được tạo ngày **19/10/2026**:

| Nhóm train | Số mẫu | Chính sách lịch sử | Ngày bắt đầu mẫu | Endpoint nhãn muộn nhất |
|---|---:|---|---|---|
| Trend classifier | 726 | Rolling 3 năm | 02/10/2023 | 30/09/2026 |
| Risk classifier | 726 | Rolling 3 năm | 02/10/2023 | 30/09/2026 |
| Density, forest, analog | 2.340 | Expanding các ngày đủ điều kiện | 25/02/2016 | 30/09/2026 |

Ngày mẫu là ngày phát sinh đặc trưng; endpoint là ngày kết thúc 20 phiên tương lai của mẫu đó. Hai ngày này khác nhau. Các phiên cuối chưa biết đủ kết quả T+20 vẫn giữ để **suy luận**, không được đưa vào train như nhãn đã biết.

Không điền ngược giá trước khi dữ liệu tồn tại. ETF thiếu dữ liệu không được tạo giá giả. OHLCV xung đột nguồn giữ missing theo quy tắc consensus; LightGBM xử lý missing ở các đầu vào cho phép. Analog yêu cầu các đặc trưng của view phải hữu hạn. Đồng thuận giữa nguồn chưa chứng minh hoàn toàn chất lượng dữ liệu hoặc thời điểm công bố lịch sử.

## 4. Phương pháp huấn luyện từng thành phần

### 4.1. Hai LightGBM classifier

Hai model học trực tiếp ba lớp bearish/sideway/bullish bằng multiclass classification. Cả hai dùng `class_weight=balanced`, tăng trọng số tương đối của lớp ít mẫu. Điểm classifier chung là trung bình bằng nhau của hai đầu ra.

Hyperparameter xuất phát từ Optuna trên các fold **quá khứ có purge**, trong nghiên cứu fixed ±5% trước đó, rồi được **tái sử dụng và train lại với nhãn ±1 sigma**. Không phải toàn bộ tham số đã được tối ưu riêng cho nhãn động. Đợt Optuna nguồn khai báo 15 trials, timeout 60 giây, 2 inner splits; không nên suy ra tất cả lần chạy đều hoàn thành đủ 15 trials nếu chưa kiểm tra từng trial log.

Các thông số chính của snapshot cuối:

| Thông số | Trend | Risk |
|---|---:|---:|
| `n_estimators` — số boosting rounds | 350 | 250 |
| `learning_rate` | 0,042721 | 0,121397 |
| `max_depth` | 5 | 3 |
| `num_leaves` — giới hạn số lá | 59 | 20 |
| `min_child_samples` | 42 | 23 |
| `colsample_bytree` | 0,819323 | 0,755471 |
| `class_weight` | balanced | balanced |
| `random_state` | 42 | 42 |

Model cây của LightGBM không có kernel linear/RBF như SVM. Các tham số thay đổi độ phức tạp, cách chia cây, learning rate và regularization.

### 4.2. Chín mươi LightGBM quantile regressors

Nhóm này học **phân vị của lợi suất tương lai**, thay vì chỉ học một nhãn cứng. Mục tiêu có hai dạng: lợi suất log T+20, và lợi suất log T+20 chia cho sigma biết tại ngày gốc.

```text
5 seed: 7, 21, 42, 84, 126
× 2 dạng mục tiêu: raw / normalized
× 9 phân vị: 0.05, 0.15, 0.25, 0.35, 0.50, 0.65, 0.75, 0.85, 0.95
= 90 model
```

Mỗi model tối ưu quantile/pinball loss. Cấu hình chính cố định: 300 boosting rounds, learning rate 0,03, max depth 4, tối đa 15 lá, min child samples 50, colsample 0,7, L1 0,1 và L2 1,0. Năm seed được lấy trung bình, không chọn seed tốt nhất theo điểm outer.

Khi suy luận: đổi kết quả normalized về lợi suất log, sắp xếp các phân vị để xử lý crossing, rồi cộng các trọng số atom cố định vào ba vùng dưới/trong/trên ±sigma. Sau đó chia cho tần suất lớp trong tập train đã trưởng thành và chuẩn hóa lại. Đây là **score cân bằng lớp từ phân phối xấp xỉ**, chưa phải xác suất đã hiệu chỉnh.

### 4.3. Tám Random Forest và phân phối lợi suất trong lá

| Nhóm | Số model | Mục tiêu dùng để học cách chia cây |
|---|---:|---|
| Forest thường | 2 | Lợi suất cuối kỳ, dạng raw và normalized |
| Magnitude forest | 2 | Lợi suất và trị tuyệt đối của nó, raw/normalized |
| Shock forest | 4 | Hai kiểu mục tiêu trên, raw/normalized, thêm 16 đặc trưng shock |

Với mục tiêu hai chiều, từng chiều được chuẩn hóa bằng mean/std **chỉ trên tập train**. Cấu hình mỗi forest: 300 cây, max depth 6, min samples leaf 30, max features 0,7, random state 42.

Kết quả dự đoán không đơn thuần là giá trị trung bình do regressor trả ra. Với mỗi phiên cần dự đoán, model tìm lá tương ứng ở từng cây, lấy các mẫu lợi suất train đã trưởng thành trong lá để đếm tỷ lệ thuộc ba lớp, rồi trung bình qua các cây. Phân phối trong lá dùng tất cả quan sát train rơi vào lá; bootstrap ảnh hưởng cấu trúc cây, không nhân bản các return atom theo số lần bootstrap. Score được cân bằng bằng prior lớp train.

### 4.4. Analog — các phiên lịch sử có trạng thái gần nhau

Analog không học một neural network hay booster riêng. Nó lưu kho trạng thái lịch sử và làm các bước:

1. Tính median/IQR của đặc trưng trên tập train; IQR bằng 0 được thay scale bằng 1.
2. Chuẩn hóa phiên cần dự đoán bằng các thống kê train đó.
3. Tìm 100 phiên gần nhất theo khoảng cách Euclidean; xử lý hòa khoảng cách theo thứ tự train cố định.
4. Gán trọng số Gaussian, bandwidth là median khoảng cách của các hàng xóm đã chọn. Nếu bandwidth bằng 0, chỉ dùng các hàng xóm có khoảng cách 0 đã chọn.
5. Dùng lợi suất T+20 đã biết của các phiên tương tự để ước lượng ba vùng nhãn, rồi cân bằng theo prior train.

Lấy trung bình bốn cách: compact/raw, compact/normalized, full/raw và full/normalized. Mọi return atom phải có endpoint trước mốc refit.

## 5. Ghép các thành phần thành một dự đoán

Ký hiệu `C` là trung bình hai classifier; `Q` là nhóm quantile; `R` là forest thường; `M` là magnitude forest; `A` là analog; `S` là shock forest. Mỗi đại lượng là một vector ba score.

```text
B = 0.50 Q + 0.25 R + 0.25 M
L = 0.75 B + 0.25 A
D = 0.75 L + 0.25 S
```

Tương đương bên trong density `D`: Q 28,125%; R 14,0625%; M 14,0625%; A 18,75%; S 25%.

Với snapshot cuối, bộ ba tham số `0.75 0.75 1.5` nghĩa là:

```text
w  = 0.75      # Tỷ trọng density sau bước temperature
Tc = 0.75      # Temperature của classifier
Td = 1.50      # Temperature của density

C_temp = normalize(C ** (1 / Tc))
D_temp = normalize(D ** (1 / Td))
raw    = (1 - w) C_temp + w D_temp
EMA[t] = (1/3) raw[t] + (2/3) EMA[t-1]   # EMA span 5
final  = 0.5 raw + 0.5 EMA
signal = argmax(final) - 1
```

Các tỷ trọng bên trong density không phải đóng góp tuyến tính cuối cùng của từng model, vì còn bước temperature và EMA. Temperature ở đây là tham số kết hợp, không chứng nhận xác suất đã được hiệu chỉnh.

Trong đánh giá lịch sử, tham số fusion được chọn từ các inner fold có purge, rồi giữ tại outer fold tương ứng:

| Fold | w | Tc | Td |
|---|---:|---:|---:|
| 1 | 0,75 | 0,75 | 1,00 |
| 2 | 0,60 | 0,75 | 0,75 |
| 3 | 0,75 | 0,75 | 1,00 |
| 4 | 0,75 | 0,75 | 1,50 |

Snapshot cuối dùng cấu hình fold 4. Nhóm thông tin bổ sung cho trend cũng được chọn bằng inner evaluation; các fold lần lượt chọn VIX, indices, control và OHLCV.

EMA tiếp tục qua cuối tuần nếu hai ngày là hai phiên liên tiếp. Nếu thiếu dự báo của một phiên giao dịch thì reset. Chạy CLI lần đầu không có state sẽ cold start, vì vậy không được đồng nhất kết quả một lần chạy đó với chuỗi lịch sử đã có EMA liên tục.

## 6. Cách đánh giá và chống nhìn trước tương lai

Sử dụng **walk-forward theo thời gian**, không random shuffle. Tổng cộng 1.560 ngày đánh giá, chia 4 outer folds, mỗi fold 390 ngày. Huấn luyện lại sau các block 63 phiên theo lịch thị trường gốc: tổng cộng 28 lần refit.

Một mẫu train chỉ được dùng nếu `label_end_date < prediction_block_start`. Có purge các mẫu có nhãn chưa trưởng thành ở biên. Nhãn và endpoint được tạo trên lịch VNINDEX đầy đủ trước khi lọc feature; không đếm T+20 trên chuỗi đã loại ngày thiếu dữ liệu.

Trend/risk classifier dùng rolling 3 năm. Quantile, forest và analog dùng expanding các mẫu đủ điều kiện. Scale/standardization/prior của mỗi lần fit chỉ lấy từ train. Smoothing chỉ dùng score hiện tại và quá khứ, không dùng nhãn tương lai.

Đã xuất/nạp lại 28 bộ native từ các mốc lịch sử và đối chiếu với nghiên cứu: **1.560/1.560 nhãn dự đoán khớp**, sai số score lớn nhất khoảng **3,33 × 10⁻¹⁶**. Audit độc lập kiểm tra 2.828 payload native và 84 receipt cohort huấn luyện. Năm test mới kiểm tra code/serialization/maturity/state/path targets đã đạt.

**Các kiểm tra này xác nhận tính nhất quán của triển khai, không chứng minh khả năng dự đoán tương lai.** Lịch sử outer đã được xem qua nhiều lần nghiên cứu; chưa có tập final test độc lập. Các nhãn T+20 còn chồng lấn, nên 1.560 ngày không phải 1.560 mẫu độc lập hoàn toàn. Dùng ETF tránh việc áp trực tiếp rổ cổ phiếu hiện tại về quá khứ, nhưng không tự chứng minh mọi nguồn dữ liệu đều có vintage point-in-time được chứng nhận.

## 7. Metrics là gì và model đạt bao nhiêu?

### 7.1. Ý nghĩa metrics

Với một lớp, coi lớp đó là positive và hai lớp còn lại là negative:

| Metric | Công thức / ý nghĩa |
|---|---|
| Precision | `TP / (TP + FP)`: trong các lần báo lớp đó, bao nhiêu lần đúng? |
| Recall | `TP / (TP + FN)`: trong các lần lớp đó thực sự xảy ra, bắt được bao nhiêu? |
| F1 mỗi lớp | `2 × Precision × Recall / (Precision + Recall)`; bằng `2TP / (2TP+FP+FN)` |
| Macro F1 | Trung bình đều F1 của bearish, sideway, bullish; không để lớp đông mẫu quyết định toàn bộ điểm |
| Mean fold macro F1 | Tính macro F1 riêng từng fold, rồi lấy trung bình 4 fold; **metric chính để so model** |
| Worst fold F1 | Macro F1 thấp nhất trong 4 fold; thể hiện giai đoạn yếu nhất đã quan sát |
| Accuracy | Số dự đoán đúng / tổng số dự đoán |
| MCC đa lớp | Mức liên hệ giữa nhãn thật và dự đoán có xét toàn bộ confusion matrix; trong [-1,1], gần 1 tốt, 0 là không có liên hệ theo thước đo này |
| Brier score | Trung bình tổng bình phương sai lệch giữa vector dự báo và vector nhãn one-hot; thấp tốt hơn |
| Log loss | Phạt khi gán ít xác suất cho lớp thực sự xảy ra; thấp tốt hơn |

F1 không phải accuracy, xác suất đúng của từng phiên hay tỷ suất lợi nhuận. “Dự đoán ngẫu nhiên thì macro F1 luôn 33,3%” cũng không đúng chung: còn phụ thuộc phân bố lớp và cách dự đoán.

### 7.2. Kết quả chính của shock_shrink đã xuất native

| Metric | Kết quả | Cách tổng hợp |
|---|---:|---|
| **Mean fold macro F1** | **51,3745%** | Trung bình 4 macro F1 |
| Worst fold macro F1 | 40,3056% | Fold thấp nhất |
| Mean fold MCC | 0,3005 | Trung bình 4 MCC |
| Accuracy | 63,7179% | 994/1.560 dự đoán đúng |
| Macro F1 gộp | 52,9824% | Gộp confusion matrix của cả 1.560 ngày |
| MCC gộp | 0,3115 | Tính trên cả 1.560 ngày |

**51,37% và 52,98% không mâu thuẫn**: một số lấy trung bình F1 từng fold, một số tính F1 sau khi gộp toàn bộ mẫu. Metric báo cáo chính vẫn là **51,37%**, không chuyển sang số cao hơn để quảng bá kết quả.

Nếu luôn dự đoán sideway trên chính tập này, accuracy là 954/1.560 = **61,15%**. Vì vậy không thể chỉ nhìn accuracy 63,72% rồi kết luận model rất mạnh. Macro F1 và kết quả từng lớp cung cấp thêm thông tin.

### 7.3. Kết quả từng giai đoạn

| Fold | Thời gian phát sinh dự báo | Số phiên | Macro F1 | Accuracy | MCC |
|---|---|---:|---:|---:|---:|
| 1 | 27/03/2020–14/10/2021 | 390 | 56,4261% | 65,1282% | 0,3706 |
| 2 | 15/10/2021–14/07/2023 | 390 | 65,4374% | 71,7949% | 0,5131 |
| 3 | 17/07/2023–07/02/2025 | 390 | 40,3056% | 57,4359% | 0,1110 |
| 4 | 10/02/2025–03/09/2026 | 390 | 43,3289% | 60,5128% | 0,2073 |

Endpoint T+20 cuối của tập đánh giá là 01/10/2026. Ngày phát sinh dự báo cuối là 03/09, không phải ngày endpoint đó.

### 7.4. Khả năng nhận diện từng lớp

**Bảng dưới gộp toàn bộ 1.560 phiên**, không phải trung bình chỉ số từng fold:

| Lớp | Số mẫu thật | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| Bearish | 208 | 45,53% | 26,92% | 33,84% |
| Sideway | 954 | 72,53% | 76,10% | 74,27% |
| Bullish | 398 | 48,62% | 53,27% | 50,84% |

Nếu lấy **trung bình F1 từng lớp qua 4 fold**, các số tương ứng là bearish **31,42%**, sideway **74,36%**, bullish **48,35%**. Trung bình ba số này bằng macro F1 chính 51,37%.

Confusion matrix gộp, hàng là nhãn thật, cột là dự đoán:

| Thật / Dự đoán | Bearish | Sideway | Bullish |
|---|---:|---:|---:|
| Bearish | 56 | 108 | 44 |
| Sideway | 48 | 726 | 180 |
| Bullish | 19 | 167 | 212 |

Ví dụ thực tế: có 208 phiên mang nhãn bearish nhưng chỉ bắt được 56, bỏ lỡ 152. Tổng số lần báo bearish là 123, trong đó 67 lần sai. Nhận diện giảm còn yếu; khả năng tốt nhất hiện tại là lớp sideway. Biến động kết quả giữa các fold cũng còn lớn.

### 7.5. So sánh ứng viên và baseline cùng bài toán

| Phương án | Mean fold macro F1 | Worst fold F1 |
|---|---:|---:|
| Mốc đầu đợt cải thiện | 49,2508% | 40,0013% |
| Analog_shrink — cao nhất đã quan sát | **51,4488%** | 39,3661% |
| Shock_shrink — đã xuất native | **51,3745%** | **40,3056%** |
| Momentum 20 phiên so với sigma hiện tại | 37,6059% | 30,1554% |
| Giữ lớp của chu kỳ 20 phiên vừa hoàn tất | 37,9343% | 30,0335% |

Shock_shrink thấp hơn analog_shrink khoảng **0,0743 điểm phần trăm** về mean F1, nhưng worst fold cao hơn khoảng **0,9395 điểm phần trăm**, và mean MCC 0,3005 cao hơn 0,2978. Đây là lý do ưu tiên xuất bản shock để chuẩn bị triển khai; chưa chứng minh nó sẽ tốt hơn trên dữ liệu tương lai.

Các thử nghiệm mới về close-only analog với lịch sử dài hơn và forest có thêm supervision đường giá chưa vượt mốc cao nhất, nên không thay ứng viên. Các kết quả trên thuộc **cùng nhãn động**; không dùng chúng để so trực tiếp với F1 của bài toán fixed ±5% cũ.

### 7.6. Kiểm tra score như xác suất

Đã thử một logistic calibrator nhân quả cố định: tối đa 504 score quá khứ có nhãn trưởng thành, ít nhất 120 mẫu và 10 mẫu/lớp, refit mỗi 20 phiên. So sánh trên **cùng 1.340 ngày có calibrator**:

| Đầu ra | Brier | Log loss |
|---|---:|---:|
| Score shock gốc | 0,52765 | 0,90394 |
| Tần suất 504 nhãn thị trường đã trưởng thành | 0,55972 | 0,96955 |
| Logistic calibration | 0,53369 | 0,93788 |

Logistic không cải thiện tổng thể so với score gốc. Riêng fold 3, cả hai còn thua baseline tần suất lớp về Brier. Point policy được giữ nguyên. Vì vậy `calibrated_probability` vẫn là `null`; không hiển thị một score như 0,509 thành “50,9% chắc chắn đi ngang”.

## 8. Metrics trên thuộc quy trình nào?

Các metrics 51,37% F1 và 63,72% accuracy thuộc **quy trình walk-forward gồm 28 lần train**, mỗi lần chỉ học từ quá khứ đã trưởng thành. Chúng không phải điểm train trên toàn dữ liệu, và cũng không phải điểm test riêng của bộ trọng số snapshot ngày 01/10.

Snapshot cuối đã được fit để có bộ model cụ thể có thể nạp và dự đoán. Tuy nhiên, nó được tạo ngày 19/10 từ dữ liệu đến 01/10. Preview không phải dự báo đã ghi từ 01/10 trước khi tương lai diễn ra. Chưa có số liệu prospective riêng đủ để báo cáo cho snapshot này; chưa có backtest giao dịch gồm chi phí để chứng minh lợi nhuận.

## 9. Cách chạy và các file nguồn để kiểm tra

Chạy snapshot đã có, không train lại:

```bash
python3 ml/predict_regime_shock.py \
  --bundle ml/artifacts/regime_shock_candidate_20261019T090555_259289Z/native \
  --parameters 0.75 0.75 1.5
```

Thêm `--require-fresh` để từ chối dữ liệu cũ quá 4 ngày lịch. Với snapshot này tại ngày lập báo cáo, lệnh phải từ chối vì dữ liệu cũ 18 ngày. Kiểm tra tuổi dữ liệu chưa thay thế việc xác minh lịch nghỉ sàn, độ trễ nguồn và thời điểm hoàn tất phiên.

Có thể dùng `--state-file /path/to/state.json` để lưu/nạp EMA giữa các lần chạy. Đây là CLI nghiên cứu cục bộ; chưa phải dịch vụ đa người dùng có khóa đồng thời và ledger dự báo bất biến. Bộ native có Python joblib, chỉ nạp các bundle cục bộ tin cậy.

Nếu cần tự train và xuất **snapshot mới từ cùng dữ liệu reviewed hiện có**:

```bash
python3 ml/build_regime_shock_candidate.py
```

Lệnh tạo thư mục artifact mới, không tự tải dữ liệu mới hay triển khai web. Muốn replay và xuất toàn bộ các mốc lịch sử, dùng `python3 ml/export_regime_shock_native.py`; đây là công việc nặng hơn chạy suy luận.

Các file liên quan, đường dẫn tính từ gốc repository:

| Mục đích | File |
|---|---|
| Metadata bộ model đã có | `ml/artifacts/regime_shock_candidate_20261019T090555_259289Z/native/bundle.json` |
| Train/xuất snapshot | `ml/build_regime_shock_candidate.py` |
| Train/xuất/replay 28 bộ lịch sử | `ml/export_regime_shock_native.py` |
| Nạp model và suy luận từng thành phần | `ml/regime_shock_native.py` |
| Tạo đầu vào, giữ cả phiên chưa có nhãn | `ml/regime_shock_features.py` |
| Ghép score, quản lý trạng thái EMA | `ml/regime_shock_score_runtime.py` |
| CLI suy luận | `ml/predict_regime_shock.py` |
| Metrics chi tiết và confusion matrix | `ml/reports/regime_shock_forest/20261019T072038_455776Z/report.json` |
| Kết quả native replay | `ml/reports/regime_shock_native/20261019T090304_754869Z/summary.json` |
| Audit độc lập, baseline và metrics tính lại | `ml/reports/regime_research/f1_goal_20261019_stage7/independent_audit.json` |
| Báo cáo chẩn đoán xác suất | `ml/reports/regime_shock_probabilities/20261019T090829_984153Z/report.json` |

**Trạng thái hiện tại:** đã có bộ trọng số và dữ liệu phụ trợ thực sự, đã kiểm tra suy luận khớp nghiên cứu và nối code server/giao diện qua worker native. TAA vẫn tắt mặc định; dữ liệu cũ sẽ trả không khả dụng và giữ SAA. Chưa chấp nhận score làm xác suất tin cậy, chưa có kiểm chứng tương lai độc lập. Cần khởi động các tiến trình, cập nhật dữ liệu và vận hành quy trình refit/ghi dự báo trước khi tuyên bố sẵn sàng dùng cho quyết định danh mục.

---

# Phần II — Hướng dẫn bàn giao: dữ liệu, train và thử model

**Ngày cập nhật hướng dẫn: 28/10/2026 (UTC+7).** Phần I bên trên giữ nguyên báo cáo ngày 19/10/2026; số liệu cũ không phải kết quả train mới đến ngày 28/10. Tài liệu này được xuất từ repository, không phải phục dựng nội dung ngoài phần ảnh đã cung cấp.

## 10. Mục tiêu và cách đọc

Thành viên mới nên thực hiện theo thứ tự: cài môi trường → thử model đã có → tải và kiểm dữ liệu → đóng băng dữ liệu → train baseline → đánh giá → thử ensemble → ghi dự báo mới để kiểm chứng tương lai. Các lệnh bên dưới chạy từ **gốc repository** trên Linux/WSL, trừ khi ghi khác.

Phải phân biệt ba bài toán:

| Bài toán | Đầu ra | Pipeline |
|---|---|---|
| Ensemble VNINDEX trong Phần I | Bearish / sideway / bullish T+20, ngưỡng ±1 sigma | `build_regime_shock_candidate.py`, `predict_regime_shock.py` |
| Regime v2 để học và so baseline | Phân loại regime theo cấu hình nhãn riêng của script | `train_regime_v2.py` |
| Dự báo từng cổ phiếu VN100 | Tăng/không tăng T+20, nhãn nhị phân trong pipeline hiện tại | `vn100_training_data.py`, `train_universal_stock_forecasts.py` |

Không so trực tiếp F1 nhị phân cổ phiếu với macro F1 ba lớp VNINDEX. VN30 là **chỉ số**, E1VFVN30 là **ETF**; không thay một chuỗi bằng chuỗi kia vì cùng có chữ VN30.

## 11. Chuẩn bị môi trường và hồ sơ chạy

```bash
python3 -m venv .venv-handover
source .venv-handover/bin/activate
python -m pip install -r ml/requirements.txt
python -m pip install joblib scipy
mkdir -p ml/reports/handover_20261028
python -m pip freeze > ml/reports/handover_20261028/environment.txt
git rev-parse HEAD > ml/reports/handover_20261028/git-head.txt
```

`ml/requirements.txt` dùng giới hạn phiên bản tối thiểu, không phải lock tái tạo tuyệt đối. Với bundle native cũ, đối chiếu môi trường trong `native/bundle.json` và `ml/requirements-regime-server.txt`; nếu môi trường khác gây lỗi nạp joblib, tạo môi trường riêng theo phiên bản gốc. Không kết luận model hỏng chỉ từ lỗi tương thích thư viện. Chưa có benchmark phần cứng/thời gian cho máy của người nhận; chạy baseline trước, theo dõi RAM/CPU rồi mới chạy toàn bộ ensemble.

Kiểm tra dependency và lệnh mà không train:

```bash
python -c "import numpy,pandas,sklearn,lightgbm,joblib; print('Dependencies OK')"
python ml/sync_vn100_data.py --help
python ml/train_regime_v2.py --help
python ml/predict_regime_shock.py --help
```

## 12. Thử ngay bộ model VNINDEX đã có

```bash
python ml/predict_regime_shock.py \
  --bundle ml/artifacts/regime_shock_candidate_20261019T090555_259289Z/native \
  --data-dir ml/data/research/brokers_2010_20261001_reviewed \
  --as-of 2026-10-01 \
  --parameters 0.75 0.75 1.5 \
  --output-json ml/reports/handover_20261028/preview_20261001.json
```

Đây là **preview lịch sử**, dùng dữ liệu reviewed cũ và EMA khởi động mới. Đọc `class_name`, `signal`, `bundle_boundary`, tuổi dữ liệu và các trường score trong JSON; signal −1/0/+1 tương ứng giảm/đi ngang/tăng. Không diễn giải score thành xác suất đúng đã hiệu chỉnh. CLI từ chối ghi đè output đã tồn tại: khi chạy lại, chọn tên file mới.

Muốn thử cơ chế lưu EMA, thêm `--state-file ml/reports/handover_20261028/ema-preview.json`; chạy tuần tự theo phiên và dùng state riêng cho từng luồng thí nghiệm. Không chạy lại một phiên tùy tiện với state đã tiến sang ngày sau. Thiếu một phiên sẽ ảnh hưởng/reset chuỗi EMA theo runtime.

Khi thử dữ liệu mới, dùng `--data-dir` trỏ tới snapshot đúng schema, `--as-of` là phiên đóng cửa thực có và thêm `--require-fresh`. Bộ bundle còn yêu cầu ngày suy luận nằm trong cửa sổ refit **63 phiên** kể từ boundary. Không sửa ngày/hash để vượt kiểm tra.

## 13. Kéo VNINDEX, VN30 và 100 cổ phiếu VN100 từ 2006

### 13.1. Phạm vi chính xác

Mục tiêu yêu cầu: **01/01/2006–28/10/2026**, gồm 100 cổ phiếu của snapshot VN100 cộng VNINDEX và VN30, tổng **102 chuỗi**. Không cần kéo thêm 30 cổ phiếu VN30 lần nữa nếu đã nằm trong VN100; kiểm tra danh sách thành viên khi nghiên cứu riêng VN30.

Tại lúc kiểm tra tài liệu này, manifest `ml/data/vn100/current/manifest.json` ghi `COMPLETE`, `requested_end=2026-10-27`, thành viên `as_of=2026-10-26`, `verification=PROVIDER_REPORTED`. Điều đó chưa xác nhận đủ giá đóng cửa ngày 28/10. Hướng dẫn dưới đây **chưa được thực thi tải mới trong lượt xuất báo cáo**.

Ngày bắt đầu yêu cầu không đồng nghĩa mọi mã đều có dữ liệu từ 2006. Kho VN30 cũ quan sát VNINDEX từ 03/01/2006 và VN30 từ 06/02/2012; cổ phiếu bắt đầu tùy lịch sử nguồn/niêm yết. Không dựng VN30 giả cho 2006–2011, không điền giá trước phiên giao dịch đầu tiên. Lịch sử VPL cũ còn khoảng thiếu đã nêu trong báo cáo dữ liệu.

Danh mục 100 mã hiện dùng nằm trong `backend/src/main/resources/market-universe/vn100-20261026.json`. Đây là rổ nguồn cung cấp ghi nhận ngày 26/10, **chưa được chứng nhận là rổ HOSE chính thức ngày 28/10** và không phải rổ tại từng ngày từ 2006. Nếu cần đúng rổ ngày 28/10, đối chiếu công bố HOSE và ngày hiệu lực trước khi chốt dataset. Nếu cần backtest thành phần lịch sử, phải thu thập lịch vào/ra rổ và mã hủy niêm yết; kéo quá khứ của 100 mã hiện tại không giải quyết survivorship bias.

### 13.2. Lệnh tải riêng, có thể tiếp tục khi gián đoạn

```bash
python ml/sync_vn100_data.py \
  --start 2006-01-01 \
  --end 2026-10-28 \
  --output ml/data/vn100/snapshot_20060101_20261028
```

Nên chạy sau khi phiên 28/10 đóng cửa và nguồn cập nhật. Nếu chạy sớm, ngày yêu cầu vẫn là 28/10 nhưng ngày cuối thực nhận có thể chỉ là 27/10. `COMPLETE` biểu thị hoàn tất thu thập các symbol theo quy tắc script, không bảo đảm mọi symbol đã có nến của ngày yêu cầu. Chạy lại đúng lệnh để tiếp tục; thêm `--refresh` để buộc kiểm tra lại nguồn cùng ngày khi dữ liệu vừa được cập nhật. Sau khi chốt snapshot cho train, không refresh vào chính snapshot đó nữa.

Chẩn đoán nhanh một vài chuỗi trước khi tải toàn bộ:

```bash
python ml/sync_vn100_data.py \
  --start 2006-01-01 --end 2026-10-28 \
  --output ml/data/vn100/diagnostic_20261028 \
  --only VNINDEX VN30 FPT
```

Thư mục chẩn đoán này thiếu universe nên không dùng train panel toàn bộ. Script thu thập dùng Python standard library, có `fcntl` nên dùng Linux/WSL; không cần cài vnstock để chạy downloader này. Tối đa hai worker, có timeout/retry/checkpoint; gặp lỗi nguồn thì xem `errors` trong manifest và chạy tiếp sau khi xử lý nguyên nhân.

### 13.3. Nguồn và cấu trúc dữ liệu

Nguồn dài hạn đang được code sử dụng là `https://nmquan.vn/data/api/nen/{ticker}.json`; DNSE Chart API là nguồn đối chiếu riêng. Đây là hành vi hiện có trong repo, không phải cam kết endpoint sẽ hoạt động mãi hoặc trả đủ lịch sử. Cổ phiếu chuẩn hóa về VND, chỉ số theo điểm. Không nhân 1.000 vào chỉ số, không nhân lần nữa giá đã là VND.

```text
snapshot_20060101_20261028/
  manifest.json
  symbols/
    VNINDEX/ohlcv.csv.gz
    VN30/ohlcv.csv.gz
    FPT/ohlcv.csv.gz
    ...
```

Mỗi symbol còn có `dnse.csv.gz`, response gốc nén, `audit.json` và `quarantine.json.gz`. Giữ nguyên hai nguồn; không lấy trung bình hay nối nguồn để che khoảng thiếu. Các CSV OHLCV có `Date,Open,High,Low,Close,Volume`.

Có thể nghiên cứu Vnstock làm nguồn thay thế/đối chiếu qua [tài liệu Market chính thức](https://vnstocks.com/docs/vnstock/thi-truong-market) và [lớp tương thích Quote](https://vnstocks.com/docs/vnstock/chuyen-doi/lop-tuong-thich). API, nguồn và quyền truy cập phụ thuộc phiên bản/gói; kiểm tra đúng tài liệu phiên bản đang cài, không thay downloader hiện tại bằng ví dụ API chưa kiểm thử. Không coi nguồn thay thế mặc nhiên có đủ dữ liệu 2006 hoặc phương pháp điều chỉnh giống nguồn cũ.

### 13.4. Kiểm tra trước khi train

```bash
python - <<'PY'
import json
from pathlib import Path
p = Path('ml/data/vn100/snapshot_20060101_20261028')
m = json.loads((p/'manifest.json').read_text())
assert m['state'] == 'COMPLETE', m.get('errors')
names = [x['ticker'] for x in m['membership']['members']]
assert len(names) == len(set(names)) == 100
for symbol in names + ['VNINDEX', 'VN30']:
    s = m['symbols'][symbol]
    print(symbol, s['rows'], s['first'], s['last'])
print('Membership:', m['membership']['as_of'], m['membership']['verification'])
PY

python ml/vn100_training_data.py \
  --data ml/data/vn100/snapshot_20060101_20261028 \
  > ml/reports/handover_20261028/panel-audit.json
```

Loader kiểm manifest/hash và tạo panel trong RAM, mặc định không lưu panel lớn. Đọc báo cáo từng mã: số phiên, ngày đầu/cuối, số phiên bị loại. Nếu một mã chậm dữ liệu hơn lịch VNINDEX, kiểm tra đình chỉ giao dịch/nguồn trước khi xử lý. Cần kiểm trùng ngày, OHLC sai, giá/volume bất hợp lệ, nhảy giá và xung đột lợi suất giữa nguồn. Mask hiện loại volume 0, phiên nhảy >20% và xung đột lợi suất theo audit; đây là quy tắc sàng lọc, không phải bằng chứng mọi dòng còn lại đều đúng.

Trước train chính thức, lưu manifest/hash, snapshot dữ liệu, phiên bản code và môi trường cùng run. Không dùng `current` đang được timer cập nhật làm dữ liệu bất biến. Corporate actions và lịch sử điều chỉnh giá chưa được chứng nhận; giải quyết sai khác nguồn trước khi công bố kết quả backtest tài chính.

## 14. Train: đi từ baseline đến ensemble

### 14.1. Học quy trình với baseline VNINDEX đã có

Các lệnh sau dùng bộ reviewed cũ để kiểm tra môi trường và quy trình. **Regime v2 có nhãn/cấu hình riêng; không tái hiện trực tiếp ensemble ±1 sigma của Phần I.**

```bash
python ml/train_regime_v2.py \
  --data-dir ml/data/research/brokers_2010_20261001_reviewed \
  --development-only --audit-only --feature-sets close close-etf

python ml/train_regime_v2.py \
  --data-dir ml/data/research/brokers_2010_20261001_reviewed \
  --development-only --quick \
  --feature-sets close close-etf --horizons 20 --models LightGBM XGBoost
```

Khi audit và chạy thử thành công, tăng ngân sách tìm tham số:

```bash
python ml/train_regime_v2.py \
  --data-dir ml/data/research/brokers_2010_20261001_reviewed \
  --development-only --feature-sets close close-etf \
  --horizons 20 --models LightGBM XGBoost --trials 30 --timeout 120
```

`--development-only` và `--quick` không chấm final holdout, không export final model. So sánh feature phải dùng cùng tập ngày hợp lệ. Chỉ close có thể sử dụng lịch sử dài hơn; thêm ETF làm ngày bắt đầu hợp lệ muộn hơn. Không ép ETF có dữ liệu từ 2006.

### 14.2. Dữ liệu mới không cắm trực tiếp vào mọi pipeline

Archive VN100 có đường dẫn `symbols/VNINDEX/ohlcv.csv.gz`, trong khi regime v2 đọc `VNINDEX.csv` và khi dùng ETF cần `E1VFVN30.csv` cùng schema/provenance phù hợp. Có công cụ riêng:

```bash
python ml/prepare_regime_data.py \
  --start 2006-01-01 --end 2026-10-28 \
  --output-dir ml/data/research/brokers_2006_20261028_candidate
```

Lệnh yêu cầu thư mục mới và lấy dữ liệu broker/consensus cho VNINDEX + ETF; **không bảo đảm broker có đủ 2006**, có thể báo lỗi độ phủ. Khi đó giữ báo cáo lỗi, không sửa mốc bắt đầu để rồi vẫn gọi dataset là đủ từ 2006. Muốn dùng nguồn dài hạn trong archive cần adapter có provenance, unit, audit và schema đúng; adapter đó là công việc tiếp theo, chưa có trong tài liệu xuất này. Không chép VN30 thành E1VFVN30.

### 14.3. Tái tạo ensemble VNINDEX đúng báo cáo

```bash
python ml/build_regime_shock_candidate.py \
  --output-dir ml/artifacts/regime_shock_handover_20261028
```

Lệnh này thực sự fit/xuất native ensemble nhưng **cố định dữ liệu `brokers_2010_20261001_reviewed` trong source**; không có `--data-dir`, không tự cập nhật đến 28/10. Nó còn kiểm hash code nghiên cứu và phụ thuộc report/plan/fusion selection cũ. Phải chia sẻ cả repo cùng artifact/report/dữ liệu liên quan, không chỉ một script. Nếu hash frozen source khác, xác minh phiên bản để tái tạo; không xóa kiểm tra hash cho chạy qua.

Muốn train ensemble bằng dữ liệu mới cần một thay đổi code riêng: tham số hóa dataset/boundary, đưa snapshot mới qua audit và feature parity, lọc endpoint trước refit, đóng băng cấu hình, rồi xuất bundle và chạy parity. Trước sửa symbol phải làm GitNexus impact theo AGENTS.md. Không ghi đè thư mục reviewed cũ để lách đường dẫn cố định.

### 14.4. Train thử model từng cổ phiếu VN100

Sau khi panel audit đạt, có thể dùng pipeline universal hiện có; chỉ xuất vào thư mục nghiên cứu mới vì mặc định script trỏ bundle về tài nguyên backend:

```bash
python ml/train_universal_stock_forecasts.py \
  --data ml/data/vn100/snapshot_20060101_20261028 \
  --output ml/reports/universal_stock_handover_20261028 \
  --bundle ml/artifacts/universal_stock_handover_20261028
```

Pipeline này có CatBoost, logistic và RBF approximation, cần thư viện ONNX theo requirements. Kiểm tra các split/ngày cố định trong source trước khi dùng để nghiệm thu: đây là recipe nghiên cứu sẵn có, không tự tạo final test mới chưa xem. Theo dõi metric theo mã, năm, độ dài lịch sử và baseline. Không coi nhiều dòng cổ phiếu cùng ngày là các quan sát thị trường độc lập.

## 15. Đánh giá và thử model đúng cách

1. Định nghĩa nhãn/horizon trước khi tune. VNINDEX ensemble là T+20 ±1 sigma; model cổ phiếu hiện tại là nhị phân theo dấu lợi suất.
2. Tạo T+20 trên lịch VNINDEX đầy đủ, sau đó mới mask feature. Không đếm 20 dòng sau khi xóa ngày thiếu dữ liệu.
3. Chia theo thời gian. Khi validation bắt đầu tại `B`, chỉ dùng mẫu train có `label_end_date < B` (pipeline cổ phiếu dùng cột `label_end`). Split panel theo ngày chung cho mọi mã, tránh cùng một ngày lọt cả train/test.
4. Fit scaler/imputer/class prior/calibration chỉ trên train. Tune trong inner folds; outer folds để đánh giá. Không random shuffle.
5. So majority, momentum và model đơn giản trên cùng cohort. Với ba lớp báo mean fold macro F1, worst fold, precision/recall từng lớp, confusion matrix, MCC và accuracy. Với cổ phiếu bổ sung metric nhị phân theo schema report.
6. Chỉ dùng Brier/log loss để đánh giá xác suất khi đầu ra được định nghĩa/phân tích phù hợp; score cân bằng lớp của ensemble chưa phải xác suất tin cậy.
7. Nếu thử chiến lược, tạo backtest riêng với thời điểm khớp lệnh sau khi tín hiệu khả dụng, phí/slippage/thanh khoản và benchmark. F1 cao hơn không tự chứng minh lợi nhuận cao hơn.
8. Ghi dự báo tương lai trước khi biết nhãn. Đợi đủ 20 phiên để chấm, kèm ngày phát sinh, endpoint, model/hash, input/hash, signal/score và EMA state. Ngày 28/10 chưa có nhãn T+20 cho dự báo phát sinh chính ngày đó.

Các mốc outer trong Phần I đã bị xem nhiều lần; không gọi lại là test độc lập. Không xóa `ml/holdout_exposure.json` hay report cũ để tạo holdout giả. Việc có thêm dữ liệu tới 28/10 cũng chưa bảo đảm có đủ một tập kiểm chứng mới đã trưởng thành.

Chạy các nhóm regression phù hợp trước khi chấp nhận bundle mới:

```bash
python -m unittest discover -s ml -p 'test_vn100*.py' -v
python -m unittest discover -s ml -p 'test_regime_shock*.py' -v
python -m unittest discover -s ml -p 'test_regime_native_scores.py' -v
```

Đây là lệnh kiểm tra đề xuất cho người thực hiện, không phải tuyên bố các test đã được chạy trong lượt xuất Markdown. Tái xuất toàn bộ mốc lịch sử bằng `export_regime_shock_native.py` là tác vụ train/replay nặng; chỉ làm khi cần so parity lịch sử, không cần cho lần preview đầu.

## 16. Các bước tiếp theo và tiêu chí bàn giao

| Thứ tự | Việc cần làm | Đầu ra cần nộp |
|---|---|---|
| 1 — Dữ liệu | Đối chiếu rổ ngày 28/10, tải 102 chuỗi, kiểm ngày cuối thực nhận | Snapshot + manifest/hash + coverage/audit + nguồn/ngày hiệu lực rổ |
| 2 — Chất lượng | Rà corporate actions, xung đột nguồn, lịch sử thiếu; phân biệt rổ hiện tại và lịch sử | Danh sách lỗi được xử lý hoặc giới hạn còn mở |
| 3 — Baseline | Chạy audit, quick, rồi development CV với recipe cố định | Cấu hình, seed, môi trường, bảng baseline và metric theo fold |
| 4 — Ensemble | Tham số hóa dataset mới bằng thay đổi code có impact review; train/xuất thư mục mới | Bundle đầy đủ + feature order + contract + checksum + train boundary |
| 5 — Kiểm thử | Nạp lại bundle, parity feature/score, maturity/purge, EMA và dữ liệu cũ | Test log + dự báo JSON tái tạo được |
| 6 — Theo dõi | Ghi dự báo từng phiên đã đóng cửa, chấm sau T+20 | Ledger dự báo + metric tương lai + drift/coverage |
| 7 — Tích hợp | Chỉ đưa candidate đạt tiêu chí vào môi trường thử trước | So sánh candidate/baseline, quyết định dùng tiếp hoặc giữ model cũ |

Một lần train có thể bàn giao khi người khác biết chính xác dùng dữ liệu nào, label nào, cột nào/thứ tự nào, fit đến ngày nào, chấm trên giai đoạn nào và chạy lệnh gì để nạp lại. Lưu `config`, `environment`, git commit kèm thay đổi chưa commit nếu có, dataset hash, metrics, predictions và artifact cạnh nhau. Giữ cả dữ liệu phụ trợ `empirical.npz` của ensemble.

## 17. Lỗi thường gặp

| Hiện tượng | Cách xử lý |
|---|---|
| Manifest INCOMPLETE hoặc hash sai | Xem errors, tiếp tục tải vào candidate chưa chốt; không train bằng dữ liệu hỏng |
| Yêu cầu đến 28/10 nhưng last là 27/10 | Chờ nến đóng cửa/nguồn cập nhật, refresh candidate rồi kiểm lại từng mã |
| Không có VN30 trước 2012 hoặc cổ phiếu mới niêm yết thiếu lịch sử | Giữ thiếu đúng thực tế; dùng model/feature thích hợp, không bịa dữ liệu |
| Freshness hoặc cửa sổ 63 phiên bị từ chối | Cập nhật đầu vào hoặc refit đúng policy; không bỏ guard để gọi là dự báo mới |
| Snapshot builder vẫn ra boundary 01/10 | Do đường dẫn dữ liệu hard-code; cần thay đổi pipeline được review ở bước 4 |
| Thiếu sources/report/plan hoặc hash frozen sai | Lấy đúng bộ nghiên cứu và phiên bản gốc; kiểm tra provenance |
| Preview khác chuỗi replay | Kiểm tra cold start EMA, state, feature schema, bundle và tập ngày |
| Điểm khác 51,37% trong báo cáo | Kiểm tra nhãn, cohort, split, mean-fold/gộp và phiên bản; baseline v2/cổ phiếu là bài toán khác |
| Cổ phiếu VND bị thành chuỗi giá 1 | Đang nhầm ID tiền mặt VND với VNDIRECT; dùng archive cổ phiếu, không lấy chuỗi CASH của app |

## 18. Tài liệu đối chiếu trong repository

- Báo cáo gốc: `docs/MODEL_VNINDEX_PHUONG_PHAP_VA_METRICS.md`.
- Quy trình baseline, exposure và dataset: `ml/REGIME_V2.md`.
- Lưu trữ VN100, mask và giới hạn: `docs/data/VN100_INGESTION_2026-10-26.md`.
- Độ phủ VN30, VNINDEX và vấn đề VPL/điều chỉnh giá: `docs/DU_LIEU_VN30_TU_2006_2026-10-25.md`.
- Cách chạy worker/server: `docs/REGIME_SERVER_VA_TAA.md`.
- Pipeline dự báo cổ phiếu: `docs/ml/UNIVERSAL_STOCK_FORECASTS_2026-10-26.md`.

Các con số trong Phần I là kết quả lịch sử được báo cáo trước đó. Lượt xuất tài liệu này chỉ kiểm tra tài liệu, CLI/source và manifest có sẵn; không tải lại toàn bộ dữ liệu, không train lại và không cập nhật model đang phục vụ.
