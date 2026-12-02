# Phân công 3 người tự train lại mô hình VNINDEX

**Nhóm gồm bạn và hai teammate. Cả ba người đều làm đủ cây quyết định, SVM nhiều kernel và mạng neural.** Mỗi người phụ trách một bộ dữ liệu; không giao một người chỉ làm học sâu, một người chỉ làm cây.

Mục tiêu là tự xây, chạy và giải thích pipeline; kết quả cũ là tài liệu đối chiếu. Chạy lại toàn bộ script mẫu hoặc chép artifact có sẵn mà không tự triển khai không tính là hoàn thành bài thực hành này.

## 1. Chia ai làm gì?

| Người | Bộ dữ liệu bắt buộc | Đầu vào cần tự dựng | Các dòng thuật toán phải làm |
|---|---|---|---|
| **Bạn** | **D2 — đầy đủ** | VNINDEX + VN30 + VN100 + tín hiệu tổng hợp 119 cổ phiếu/vốn hóa, 72 thuộc tính chính | Cây + kernel + neural |
| **Teammate 1** | **D0 — chỉ VNINDEX** | Giá/khối lượng và chỉ báo kỹ thuật VNINDEX, 32 thuộc tính chính | Cây + kernel + neural |
| **Teammate 2** | **D1 — thêm hai chỉ số** | D0 + tín hiệu VN30/VN100 và quan hệ với VNINDEX, 52 thuộc tính chính | Cây + kernel + neural |

Có thể thay tên trong bảng bằng tên thật. Bạn nhận phần nhiều dữ liệu nhất; hai teammate vẫn phải tự viết đủ ba dòng thuật toán và hiểu toàn bộ bước từ CSV đến metric.

**D0/D1/D2 không phải năm train. Cả ba train từ 2006.** Mã/chỉ số/vốn hóa chưa có lịch sử thì giữ thiếu; không điền dữ liệu hiện tại về quá khứ.

## 2. Danh sách model bắt buộc cho từng người

Mỗi người thực hiện **cùng danh sách 14 cấu hình thuật toán/quy tắc** sau, trên bộ dữ liệu của mình:

| Dòng | Model/quy tắc | Kernel phải ghi trong kết quả | Công việc |
|---|---|---|---|
| Cây | Decision Tree | Không áp dụng | Tune độ sâu và số mẫu tối thiểu ở lá |
| Cây | Random Forest | Không áp dụng | Tune số cây, độ sâu, lá và số feature được xét |
| Cây | LightGBM | Không áp dụng | Tune số vòng, số lá, learning rate, regularization |
| Cây | XGBoost | Không áp dụng | Tune độ sâu, số vòng, learning rate, regularization |
| Kernel | SVM linear | **`linear`** | Tune `C` |
| Kernel | SVM RBF | **`rbf`** | Tune `C`, `gamma` |
| Kernel | SVM polynomial | **`poly`** | Tune `C`, `gamma`, `degree=2/3`, `coef0` |
| Kernel | SVM sigmoid | **`sigmoid`** | Tune `C`, `gamma`, `coef0` |
| Neural | MLP | Không áp dụng | Vector feature ngày hiện tại, mạng nhỏ |
| Neural chuỗi | GRU | Không áp dụng | Chuỗi 20/60 phiên kết thúc ở ngày dự báo |
| Neural chuỗi | LSTM | Không áp dụng | Chuỗi 20/60 phiên kết thúc ở ngày dự báo |
| Đối chứng | Logistic Regression | Không áp dụng | Scaler + regularization |
| Đối chứng | Dummy majority | Không áp dụng | Chọn lớp đông nhất **chỉ từ train** |
| Đối chứng | Quy tắc MA20/MA50 | Không áp dụng | Tăng khi Close > MA20 > MA50; giảm khi Close < MA20 < MA50; còn lại đi ngang |

**Không chỉ train một SVM rồi ghi “đã làm kernel”.** Bốn kernel là bốn dòng kết quả riêng. Mỗi dòng phải có bộ dữ liệu và cấu hình được chọn. Điểm trung bình của `poly` có thể gồm degree khác nhau giữa các fold; phải lưu tham số từng fold.

### Ngân sách khởi đầu để đối chiếu lượt đã chạy

- Tối đa 20 cấu hình lấy mẫu/model; loại trùng. Với SVM linear hoặc Logistic chỉ có 5 giá trị `C` thì không chạy 20 lần giống nhau.
- `C`: 0,01 / 0,1 / 1 / 10 / 100.
- `gamma`: `scale` / 0,001 / 0,01 / 0,1; `coef0`: 0 / 1; polynomial degree: 2 / 3.
- Neural: hidden size 16/32/64, dropout 0/0,2/0,4, learning rate 0,0005/0,001/0,003, weight decay 0,0001/0,001/0,01; tối đa 20 epoch, patience 3 trong inner validation.
- MLP nhận một vector ngày hiện tại; GRU/LSTM tune lookback 20/60. Khi so hai cửa sổ, giữ chung ngày đánh giá.
- Seed lấy mẫu cấu hình 42. Với model có yếu tố ngẫu nhiên, lặp outer fit bằng seed **17, 42, 2026**. SVM/Dummy/quy tắc MA dùng seed 42 theo mốc cũ; các lần lặp xác định giống nhau không được tính như bằng chứng độc lập.
- Tuning cây và cách lấy mẫu cụ thể tham khảo snapshot, nhưng phải lưu **danh sách cấu hình thật đã thử**, không chỉ ghi khoảng tìm kiếm.

Không cần mua GPU. Chạy bằng CPU được nếu thời gian cho phép; ghi thiết bị và phiên bản thư viện. Chạy nối tiếp trên cùng một GPU nếu dùng chung máy.

## 3. Dữ liệu dùng chung nhưng mỗi người phải tự hiểu và xử lý

Nguồn CSV: [thư mục từng mã](../../ml/data/team_vnindex_2006_20261029/prices/). Nhãn dự báo là **VNINDEX sau 20 phiên**, không phải nhãn của từng cổ phiếu và không phải nhãn giao cắt MA.

Mỗi người phải tự làm:

1. Đọc CSV, chuẩn hóa ngày, kiểm tra ngày trùng, thứ tự, giá/khối lượng không hợp lệ.
2. Tạo đúng feature trong bộ mình phụ trách, chỉ dùng thông tin đã có đến ngày t.
3. Ghép chỉ số/cổ phiếu theo ngày giao dịch VNINDEX, không ghép theo số dòng hoặc bù ngày nghỉ giả.
4. Tạo nhãn, `label_end_date`, dấu thiếu; xây scaler/imputer và model trong pipeline.
5. Tạo dự đoán từng ngày và tự tính lại metric từ dự đoán đó.

Các tệp tham chiếu để đối chiếu, không thay thế bài tự triển khai:

- [features.json](../../ml/reports/team_trend_all_history_20261106/features.json): allowlist chính xác 32/52/72 feature.
- [dataset.parquet](../../ml/reports/team_trend_all_history_20261106/dataset.parquet): bảng tham chiếu để so ngày, nhãn và giá trị feature sau khi tự dựng.
- [folds.json](../../ml/reports/team_trend_all_history_20261106/folds.json): ngày đánh giá chung và thông tin train.
- [source_coverage.csv](../../ml/reports/team_trend_all_history_20261106/source_coverage.csv): lịch sử từng mã và hash nguồn.
- [source_snapshot.py](../../ml/reports/team_trend_all_history_20261106/source_snapshot.py): công thức, không gian tuning và cách chạy của lượt tham chiếu đã khóa.

Không tự đổi sang RSI/ATR có cách làm mượt khác rồi coi là tái lập cùng feature. Lượt tham chiếu dùng RSI14 dựa trên trung bình đơn giản, ATR14 là trung bình biên độ thực; MACD dùng EMA12/26 và đường tín hiệu EMA9. Nếu đổi công thức, ghi rõ thành một biến thể nghiên cứu riêng.

### Đầu việc riêng theo bộ dữ liệu

| Người | Phần cần chứng minh hiểu |
|---|---|
| Teammate 1 — D0 | MA20/50/200, RSI, MACD, return, volatility, volume; phân biệt tín hiệu đầu vào với nhãn tương lai |
| Teammate 2 — D1 | Toàn bộ D0; thêm VN30/VN100, spread/correlation, xử lý giai đoạn chỉ số chưa có dữ liệu mà vẫn giữ train từ 2006 |
| Bạn — D2 | Toàn bộ D1; tổng hợp breadth, vốn hóa, trọng số phiên trước, top5 tại từng ngày và độ phủ; phân biệt tỷ trọng nhóm với trọng số chỉ số chính thức |

## 4. Nhãn và cách chia thời gian bắt buộc giống nhau

```text
r20(t) = ln(Close(t+20) / Close(t))
sigma(t) = std(20 lợi suất log ngày gần nhất, ddof=1) × sqrt(20)

0 = Giảm      nếu r20 < −sigma
1 = Đi ngang  nếu −sigma ≤ r20 ≤ sigma
2 = Tăng      nếu r20 > +sigma
```

Chỉ dùng sigma quá khứ. Phần cuối chưa có Close(t+20) thì chưa có nhãn, không gán đi ngang.

| Năm đánh giá ngoài | Train mở rộng từ 2006 đến trước năm đánh giá | Số mẫu train tham chiếu sau purge |
|---|---|---:|
| 2022 | 2006–2021 | 3.909 |
| 2023 | 2006–2022 | 4.158 |
| 2024 | 2006–2023 | 4.407 |
| 2025 | 2006–2024 | 4.657 |
| 2026 đến 30/09 | 2006–2025 | 4.906 |

Mẫu train đầu là **04/04/2006** sau 60 phiên nhìn lại chung. Cả nhóm phải có cùng ngày đánh giá; năm 2026 chỉ đến origin cuối đủ nhãn do nguồn giá dừng 28/10/2026.

- Trong mỗi outer train, dùng **3 inner folds theo thời gian** để tuning.
- Mốc chia inner theo số mẫu train, tham chiếu các phần 55% → 70% → 85% → 100%; train trước, validation sau, purge lại từng ranh giới. Snapshot ghi cách lấy chỉ số cụ thể để đối chiếu.
- Loại mẫu train có **`label_end_date >= ngày bắt đầu validation/evaluation`**. Không chỉ cắt theo ngày feature, không random chia 80/20.
- Fit imputer/scaler/class weights bằng train. Lượt tham chiếu dùng median, cột trống hoàn toàn trong train có giá trị thay thế 0 và có mask; không dùng giá trị hay thống kê tương lai để lấp quá khứ.
- Tuning, early stopping và chọn ngưỡng không được nhìn outer evaluation. Model neural dùng số epoch chọn từ inner folds để fit outer train.
- Scaler của GRU/LSTM chỉ fit các hàng nằm trong cửa sổ đầu vào train. Chuỗi dự báo kết thúc ở t, không được chứa t+1.
- Mọi người giữ cùng protocol trước, rồi mới thử cải tiến riêng có tên và bảng so sánh riêng.

## 5. Metrics và mẫu bảng bắt buộc bàn giao

| Metric | Cần đọc được điều gì? |
|---|---|
| **Macro-F1** | Điểm cân bằng cả ba lớp; là tiêu chí chính chọn cấu hình bằng inner validation |
| **Balanced Accuracy** | Recall trung bình các lớp; bổ sung góc nhìn mất cân bằng |
| **Precision giảm** | Cảnh báo giảm bao nhiêu lần đúng? |
| **Recall giảm** | Bỏ sót bao nhiêu nhãn giảm thực tế? |
| **Precision/Recall/F1/support từng lớp** | Model có đang bỏ hẳn một lớp không và mẫu có đủ không? |
| **Confusion matrix 3×3** | Bao nhiêu nhãn giảm bị đoán tăng/đi ngang? |
| Accuracy | Chỉ số phụ; so với cách luôn đoán đi ngang, không dùng một mình để chọn thắng |
| Thời gian train/inference, kích thước | Mức tài nguyên và khả năng chạy ứng dụng |

Chỉ định lớp `[0,1,2]` khi tính Macro-F1 và xử lý chia 0 nhất quán. Nếu fold thiếu một lớp, báo rõ support và cách tính Balanced Accuracy. Log Loss chỉ bổ sung khi đầu ra có ngữ nghĩa xác suất; không biến score SVM hay score cân bằng lớp thành độ tin cậy đã hiệu chỉnh.

**Bảng của mỗi người phải ghi cả D và kernel ngay từng dòng**, ví dụ:

| Người | Bộ dữ liệu | Model | Kernel | Năm đánh giá | Seed | Macro-F1 | Balanced Accuracy | Precision giảm | Recall giảm |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| Teammate 1 | D0 — chỉ VNINDEX | SVM | `rbf` | 2022 | 42 | tự chạy | tự chạy | tự chạy | tự chạy |
| Teammate 2 | D1 — ba chỉ số | SVM | `poly`, ghi degree trong config | 2022 | 42 | tự chạy | tự chạy | tự chạy | tự chạy |
| Bạn | D2 — thêm cổ phiếu/vốn hóa | LightGBM | Không áp dụng | 2022 | 42 | tự chạy | tự chạy | tự chạy | tự chạy |

Đây là mẫu định dạng, không phải kết quả đã train. Khi tổng hợp, trung bình seed trong từng năm rồi trung bình 5 năm; báo thêm độ lệch giữa năm. Không lấy điểm năm tốt nhất đại diện toàn model.

## 6. Mỗi người phải nộp những gì?

Không nộp chỉ một ảnh accuracy hoặc một file model. Mỗi người bàn giao:

1. **Code tự viết**: đọc dữ liệu, tạo feature/nhãn, train, tuning và đánh giá; chỉ rõ phần dùng chung và phần tự làm.
2. **Config chạy**: D nào, model/kernel nào, tham số từng thử nghiệm, seed, số inner fold, phiên bản thư viện và phần cứng.
3. **Feature và split audit**: tên cột, lịch sử từ 2006, số mẫu, ngày train/đánh giá, max label end; so sánh với bảng tham chiếu và giải thích sai khác.
4. **`predictions.csv`**: ngày, ngày đáo hạn nhãn, nhãn thật, nhãn dự báo, model/kernel/D/fold/seed; nếu có score phải ghi ngữ nghĩa.
5. **`metrics.csv` + confusion matrices**: đủ từng năm và tổng hợp, precision/recall từng lớp, không chỉ số trung bình đẹp.
6. **Artifact và kiểm tra nạp lại**: model cùng preprocessing; nạp lại dự đoán được cùng nhãn đã lưu mà không fit lại.
7. **Báo cáo cá nhân ngắn**: model nào tốt trên bộ dữ liệu được giao, yếu ở đâu, tại sao accuracy không đủ, lỗi từng gặp và cách sửa.
8. **Một thí nghiệm bỏ nhóm tín hiệu**, trên ứng viên chọn bằng validation: người D0 bỏ nhóm MA; người D1 bỏ phần chỉ số bổ sung để đối chiếu D0; người D2 bỏ vốn hóa hoặc số mã/độ phủ. Giữ chung ngày chấm và ghi đây là nghiên cứu hồi cứu.

Nếu tái lập đủ protocol, mỗi người có **70 tổ hợp model/năm** (14 × 5), **150 bản ghi model/năm/seed** và **30 artifact fit cuối** sau khi dùng đủ 5.108 nhãn đã đáo hạn. Đối với neural, lưu cả epoch được chọn từ inner folds. Các số này là số lượng bàn giao tham chiếu, không phải số mẫu thống kê độc lập.

Thư mục đề xuất, mỗi người ghi vào phần của mình để tránh ghi đè:

```text
ml/experiments/team_reproduction/
  ban_D2/
  teammate1_D0/
  teammate2_D1/

ml/reports/team_reproduction/
  ban_D2/
  teammate1_D0/
  teammate2_D1/
```

Đây là bố cục đề xuất; không ghi đè campaign tham chiếu hay model đang triển khai. Không cần tạo lại dữ liệu nguồn hoặc sao chép 122 CSV vào từng thư mục cá nhân.

## 7. Các mốc kiểm tra để mọi người thực sự làm

| Mốc | Cần trình bày trực tiếp |
|---|---|
| 1 — Hiểu dữ liệu | Chỉ một dòng cụ thể: ngày t, các feature MA/volume, ngày t+20 và cách gán nhãn |
| 2 — Chạy tối thiểu | Tự chạy baseline và một model của mỗi dòng trên một fold; chỉ ra nơi fit scaler và purge |
| 3 — Chạy đủ | Nộp 14 cấu hình × 5 năm, log tuning/seed, dự đoán từng ngày và metric |
| 4 — Hiểu lỗi | Đọc confusion matrix, giải thích nhãn giảm bị đoán thành gì; kiểm tra artifact nạp lại |
| 5 — Tự đánh giá | Trình bày ablation của mình, so với baseline, giải thích khác biệt với lượt tham chiếu |

Cuối cùng mỗi người đọc code của một người khác và chọn một model/fold để kiểm tra chéo. Kết quả neural có thể lệch nhẹ do môi trường; trước khi sửa tham số để “khớp điểm”, kiểm tra ngày mẫu, công thức, nhãn, preprocessing và seed. **Không tune outer test chỉ để đạt các con số đã biết.**

## 8. Mốc kết quả cũ để đối chiếu, không phải chỉ tiêu phải đạt

| Bộ dữ liệu | Model đáng xem trong lượt cũ | Kernel | Macro-F1 cũ, trung bình năm |
|---|---|---|---:|
| D0 | XGBoost | Không áp dụng | 0,3982 |
| D0 | Random Forest | Không áp dụng | 0,3973 |
| D1 | XGBoost | Không áp dụng | 0,4128 |
| D1 | SVM | `poly`; degree tùy năm | 0,3851 |
| D2 | LightGBM | Không áp dụng | 0,4613 |
| D2 | MLP | Không áp dụng | 0,3793 |

Các kết quả này không thay thế bài tự làm. Dữ liệu đánh giá đã được xem, nên gọi là **tái lập benchmark hồi cứu**, không phải một test mới chưa từng biết. Chưa suy ra lợi nhuận hay chất lượng chia tiền từ F1.

Đọc thêm: [báo cáo kết quả và giải nghĩa MA/metric/kernel](BAO_CAO_DANH_GIA_XU_HUONG_DE_HIEU_2026-11-06.md).
