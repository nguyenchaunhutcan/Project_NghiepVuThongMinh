# Đánh giá mô hình dự báo xu hướng VNINDEX — bản giải thích dễ hiểu

Ngày đánh giá: **06/11/2026**. Nguồn kết quả: campaign `team_trend_all_history_20261106` trên máy local. Toàn bộ **210 tổ hợp đánh giá, 450 bản ghi metric và 90 model fit cuối đã hoàn tất**, không có lỗi train; kiểm tra kết quả **PASS**.

## 1. Kết luận: nên chọn hướng nào?

**Ứng viên chính để nghiên cứu tiếp: LightGBM dùng tín hiệu VNINDEX, VN30, VN100, cộng độ rộng và vốn hóa của nhóm 119 cổ phiếu theo dõi.** Đây là cấu hình có Macro-F1 trung bình cao nhất trong các thử nghiệm đã chạy: **0,4613**.

Tuy nhiên, **chưa đủ căn cứ dùng để tự động chia tiền hoặc khẳng định kiếm được lợi nhuận**. Khả năng nhận ra nhãn giảm còn yếu, kết quả thay đổi theo năm, và chưa có kiểm định trên giai đoạn mới chưa từng xem. Lượt này chưa backtest lợi nhuận sau chi phí và chưa so trực tiếp với ensemble đang dùng trong ứng dụng.

| Vai trò | Model | Bộ dữ liệu | Kernel SVM | Macro-F1 | Balanced Accuracy | Precision giảm | Recall giảm |
|---|---|---|---|---:|---:|---:|---:|
| Ứng viên chính | **LightGBM** | **D2 — ba chỉ số + 119 cổ phiếu/vốn hóa** | Không áp dụng | **0,4613** | **48,0%** | **39,2%** | **17,9%** |
| Đối chứng boosting | XGBoost | **D1 — VNINDEX/VN30/VN100** | Không áp dụng | 0,4128 | 43,9% | 37,1% | 16,7% |
| Đối chứng dữ liệu đơn giản | Random Forest | **D0 — chỉ VNINDEX** | Không áp dụng | 0,3973 | 42,0% | 42,6% | 19,9% |
| Tốt nhất nhóm kernel | SVM | **D1 — VNINDEX/VN30/VN100** | **`poly`, bậc 2/3 tùy năm** | 0,3851 | 41,9% | 21,6% | 11,0% |
| Tốt nhất nhóm neural | MLP | **D2 — ba chỉ số + 119 cổ phiếu/vốn hóa** | Không áp dụng | 0,3793 | 39,6% | 17,6% | 11,7% |
| Quy tắc đối chứng | MA20/MA50 | D0; chạy trên D1/D2 cho cùng kết quả | Không áp dụng | 0,2890 | 30,3% | 5,8% | 9,5% |
| Đối chứng tối thiểu | Đoán lớp đông nhất | D0; chạy trên D1/D2 cho cùng kết quả | Không áp dụng | 0,2592 | 33,3% | 0% | 0% |

**D0 = chỉ VNINDEX; D1 = thêm VN30/VN100; D2 = thêm tín hiệu nhóm 119 mã/vốn hóa.** Đây là bộ thuộc tính đầu vào; cả ba đều giữ lịch sử train từ 2006. Cột kernel chỉ áp dụng cho SVM; LightGBM/Random Forest/MLP không có kernel SVM để điền.

**Giao việc cho nhóm:** xem [phân công bạn và hai teammate tự train lại](PHAN_CONG_TU_TRAIN_LAI_3_NGUOI_2026-11-06.md). Mỗi người phải làm đủ cây, kernel và học sâu trên bộ dữ liệu được giao.

Mỗi số được tính bằng cách trung bình các seed trong từng năm, rồi coi 5 năm đánh giá có trọng số ngang nhau. **Macro-F1 0,4613 không có nghĩa đoán đúng 46,13% số phiên.**

Đề xuất giữ LightGBM làm ứng viên chính, Random Forest chỉ dùng VNINDEX làm đối chứng gọn và tương đối ổn định, XGBoost làm đối chứng boosting. Nhóm neural/kernel vẫn có kết quả để viết so sánh, nhưng chưa cho thấy cần ưu tiên hơn cấu hình LightGBM trong phạm vi thử nghiệm này.

## 2. Dữ liệu đã dùng là gì? D0/D1/D2 nghĩa là gì?

Các chữ D0/D1/D2 **chỉ là tên đặt cho ba bộ đầu vào**, không phải tên model, mức chất lượng hay năm dữ liệu. Trong phần còn lại có thể đọc bằng tên đầy đủ:

| Tên dễ hiểu | Tên trong CSV cũ | Thông tin đầu vào | Số thuộc tính chính |
|---|---|---|---:|
| **Chỉ VNINDEX** | D0 | Giá, khối lượng, MA, động lượng, biến động và tín hiệu nến của VNINDEX | 32 |
| **Thêm VN30 và VN100** | D1 | Toàn bộ nhóm trên, cộng tín hiệu của VN30/VN100 và quan hệ với VNINDEX | 52 |
| **Thêm nhóm cổ phiếu và vốn hóa** | D2 | Toàn bộ nhóm trên, cộng tín hiệu tổng hợp từ 119 mã có dữ liệu hợp lệ tại từng ngày | 72 |

“72 thuộc tính” là 72 cột thông tin chính. Bộ xử lý còn thêm dấu báo thiếu cho từng cột; đầu vào số thực tế của model có cả các dấu này. **Không đưa nguyên mọi cột metadata của CSV vào model.**

### Lịch sử từ 2006 được dùng như thế nào?

- Nguồn gồm **122 file giá, 415.167 dòng**: 3 chỉ số và 119 cổ phiếu.
- VNINDEX bắt đầu **03/01/2006**. Có 18 cổ phiếu bắt đầu trong 2006; những mã niêm yết muộn không bị gán lịch sử giả về 2006.
- Mẫu train đầu là **04/04/2006**, sau cửa sổ nhìn lại 60 phiên dùng chung. Chỉ báo dài như MA200 chưa có đủ lịch sử vẫn được đánh dấu thiếu.
- **Cả ba bộ đều train mở rộng từ 2006.** Các năm 2022–2026 là giai đoạn đánh giá, không phải thời điểm bắt đầu train.
- VN30/VN100 và vốn hóa chưa tồn tại hoặc chưa có dữ liệu ở một ngày thì giữ thiếu. Giá trị thay thế được học trong train, kèm dấu thiếu; không lấy số liệu hiện tại điền ngược quá khứ.
- Giá nguồn dừng ở **28/10/2026**. Vì nhãn cần biết 20 phiên tương lai, ngày phát dự báo cuối có nhãn để chấm là **30/09/2026**.

| Đánh giá năm nào? | Train từ năm nào? | Số mẫu train sau cắt nhãn giao ranh giới |
|---|---|---:|
| 2022 | 2006 đến trước 2022 | 3.909 |
| 2023 | 2006 đến trước 2023 | 4.158 |
| 2024 | 2006 đến trước 2024 | 4.407 |
| 2025 | 2006 đến trước 2025 | 4.657 |
| 2026 | 2006 đến trước 2026 | 4.906 |
| Fit model cuối | Toàn nhãn đã biết đến 28/10/2026 | 5.108 |

**Một mẫu dự báo VNINDEX là một phiên chỉ số.** Không cộng 415.167 dòng của nhiều mã thành 415.167 mẫu VNINDEX độc lập. Giai đoạn đánh giá có **1.179 ngày dự báo khác nhau**; 450 bản ghi metric là kết quả của nhiều model/năm/seed, không phải 450 tập dữ liệu độc lập.

### Nhóm 119 cổ phiếu được dùng thế nào?

Model không dự báo riêng từng mã trong lượt này. Các chuỗi cổ phiếu được tổng hợp thành các thuộc tính như:

- Bao nhiêu phần trăm mã đang tăng, giảm hoặc nằm trên MA20/MA50?
- Lợi suất trung bình khi coi mỗi mã ngang nhau khác gì lợi suất có trọng số vốn hóa?
- Năm mã vốn hóa lớn nhất đang chiếm bao nhiêu trong nhóm có vốn hóa hợp lệ?
- Nhóm đang theo dõi bao phủ bao nhiêu vốn hóa VNINDEX, khi có mẫu số tương ứng?
- Có bao nhiêu mã quan sát được ở ngày đó?

Trọng số dùng cho đóng góp phiên t lấy từ phiên trước. **Trọng số trong nhóm theo dõi không phải trọng số VN30 chính thức**; độ rộng của 119 mã cũng không phải thống kê đầy đủ mọi mã trên HOSE. Không phải cả 119 mã đều có vốn hóa ở mọi thời điểm.

Vốn hóa ở đây là thông tin đầu vào để dự báo thị trường. Nó **không tự chuyển thành tỷ trọng chia tiền** cho từng mã.

## 3. Model đang dự báo điều gì?

Sau khi phiên t đóng cửa, dự báo trạng thái VNINDEX trong **20 phiên giao dịch tiếp theo**, khoảng một tháng giao dịch:

| Nhãn | Cách hiểu |
|---|---|
| Bearish / Giảm | Lợi suất sau 20 phiên thấp hơn ngưỡng giảm |
| Sideway / Đi ngang | Lợi suất sau 20 phiên nằm trong vùng trung tính, vẫn có thể tăng/giảm nhẹ |
| Bullish / Tăng | Lợi suất sau 20 phiên cao hơn ngưỡng tăng |

Ngưỡng thay đổi theo độ biến động đã biết ở ngày dự báo, không cố định ±5%:

```text
Lợi suất tương lai = ln(Close sau 20 phiên / Close hôm nay)
Ngưỡng = độ lệch chuẩn 20 lợi suất log hằng ngày gần nhất × căn bậc hai của 20

Giảm:     lợi suất tương lai < −ngưỡng
Đi ngang: −ngưỡng ≤ lợi suất tương lai ≤ +ngưỡng
Tăng:     lợi suất tương lai > +ngưỡng
```

`ln` là logarit tự nhiên, một cách biểu diễn lợi suất. `Close` là giá đóng cửa; với VNINDEX, đó là mức điểm chỉ số. Phần giá sau 20 phiên chỉ dùng tạo nhãn để học/chấm; không được đưa vào đầu vào khi dự báo.

## 4. MA và những thuật ngữ trong tín hiệu là gì?

### MA — đường trung bình động

**MA20 là trung bình giá đóng cửa của 20 phiên gần nhất.** MA50/MA200 tương tự với 50/200 phiên. Đây là phiên giao dịch, không phải ngày lịch.

Ví dụ MA20 = 1.200 điểm, VNINDEX đóng cửa 1.230 điểm: chỉ số đang cao hơn MA20 **2,5%**, vì `1230/1200 − 1 = 0,025`.

- Giá trên MA20: giá hiện tại cao hơn mức trung bình ngắn hạn.
- MA20 trên MA50: trung bình ngắn hạn cao hơn trung bình dài hơn.
- MA20 cắt lên MA50: quan hệ hai đường vừa đổi chiều.
- Độ dốc MA: trung bình động đang tăng/giảm bao nhiêu so với vài phiên trước.

Các dấu hiệu này mô tả quá khứ/hiện tại. **Không có quy tắc “trên MA thì chắc chắn sẽ tăng”.** Model học xem các tổ hợp tín hiệu có liên hệ với nhãn tương lai hay không.

### Bảng giải nghĩa tín hiệu

| Thuật ngữ | Nghĩa dễ hiểu và cách dùng trong lượt này |
|---|---|
| Feature / thuộc tính | Một con số đầu vào: ví dụ khoảng cách giá tới MA20 hoặc tỷ lệ cổ phiếu tăng |
| OHLCV | Open/High/Low/Close/Volume: mở cửa, cao nhất, thấp nhất, đóng cửa, khối lượng |
| Return / lợi suất | Mức thay đổi giá theo tỷ lệ; return20 = Close hôm nay / Close 20 phiên trước − 1 |
| Momentum / động lượng | Giá đang có xu hướng tăng/giảm mạnh đến đâu, biểu diễn bằng lợi suất quá khứ, RSI, MACD… |
| RSI14 | Chỉ báo động lượng 0–100. Code lượt này dùng trung bình phần tăng/giảm trong 14 phiên; không mặc định giống bản RSI làm mượt Wilder của mọi thư viện |
| EMA | Trung bình động đặt trọng số cao hơn cho giá gần đây; khác MA đơn giản coi các phiên ngang nhau |
| MACD | Chênh lệch EMA12 và EMA26; histogram là chênh với đường tín hiệu EMA9. Trong dữ liệu train, các giá trị này được chia Close để chuẩn hóa |
| Volatility / biến động | Mức độ dao động lợi suất; lượt này có độ lệch chuẩn lợi suất log 20/60 phiên |
| ATR14 | Trung bình 14 phiên của biên độ thực, có xét chênh so với close trước. Code dùng trung bình đơn giản, chia Close; không phải mọi biến thể ATR làm mượt |
| Bollinger Bands | Dải quanh MA20 dựa trên độ lệch chuẩn giá; dùng độ rộng dải và vị trí giá trong dải |
| Drawdown | Giá giảm bao nhiêu so với đỉnh trong cửa sổ quá khứ, ở đây có 60/120 phiên |
| Relative volume | Khối lượng hôm nay / khối lượng trung bình 20 phiên; 1,5 nghĩa là gấp 1,5 lần |
| Breadth / độ rộng | Bao nhiêu mã trong nhóm tăng/giảm hoặc nằm trên đường MA, giúp thấy xu hướng có lan rộng không |
| Market cap / vốn hóa | Giá trị thị trường của cổ phiếu doanh nghiệp; ở đây lấy chuỗi lịch sử từ bundle, không cố định bằng vốn hóa hiện tại |
| Equal weight | Coi các mã có dữ liệu hợp lệ ngang nhau khi tính tín hiệu nhóm |
| Capitalization weight | Khi tính tín hiệu nhóm, mã vốn hóa lớn hơn có trọng số lớn hơn; chỉ áp dụng trên tập có dữ liệu hợp lệ |
| Correlation / tương quan | Hai chuỗi lợi suất thường biến động cùng hay ngược chiều; không phải quan hệ nhân quả |
| Spread | Chênh lệch giữa hai giá trị, ví dụ lợi suất VN30 trừ lợi suất VNINDEX |
| Missing mask | Cột báo có/không thiếu dữ liệu, giúp phân biệt “chưa biết” với giá trị số 0 thật |

## 5. Các dòng thuật toán khác nhau thế nào?

| Dòng / model | Cách hiểu |
|---|---|
| Cây quyết định | Học các câu hỏi điều kiện, như giá cách MA bao nhiêu và biến động cao/thấp, rồi đưa ra nhãn |
| Random Forest | Kết hợp nhiều cây học khác nhau để giảm phụ thuộc vào một cây |
| LightGBM / XGBoost | Nhiều cây được học nối tiếp để sửa sai; có kiểm soát độ phức tạp |
| Logistic Regression | Học ranh giới phân loại tuyến tính sau chuẩn hóa; là đối chứng đơn giản |
| SVM | Tìm ranh giới phân biệt các lớp; kernel quyết định cách mô hình biểu diễn quan hệ giữa mẫu |
| SVM linear | Ranh giới tuyến tính |
| SVM RBF | Cho phép quan hệ phi tuyến dựa trên khoảng cách giữa các mẫu |
| SVM polynomial | Xét tương tác dạng đa thức, lượt này thử bậc 2/3 |
| SVM sigmoid | Một lựa chọn hàm phi tuyến khác; không phải đổi sang mạng neural hoàn chỉnh |
| MLP | Mạng neural nhận vector thuộc tính của ngày dự báo |
| GRU / LSTM | Mạng neural đọc chuỗi thuộc tính quá khứ, lượt này thử cửa sổ 20/60 phiên |

MLP thuộc nhóm mạng neural, nhưng không xử lý chuỗi như GRU/LSTM trong cách triển khai này. Mạng chuỗi có biểu diễn lịch sử khác cây/SVM, nên kết quả của chúng phản ánh **cả thuật toán và biểu diễn đầu vào**, không phải phép so riêng thuật toán tuyệt đối.

“Đổi kernel” ở đây nói về SVM. Cây không có kernel kiểu SVM; kernel của CNN lại là bộ lọc theo thời gian/không gian, một nghĩa khác. Lượt này không chạy CNN hay Transformer.

### Kernel cụ thể của SVM đứng đầu nhóm

Dòng SVM tốt nhất trong bảng đầu là **D1 + `kernel="poly"`**, không phải gộp cả bốn kernel rồi lấy chung một điểm. Các tham số được chọn riêng trong validation trước mỗi năm đánh giá:

| Năm đánh giá | Bộ dữ liệu | Kernel | Bậc `degree` | `C` | `gamma` | `coef0` |
|---|---|---|---:|---:|---|---:|
| 2022 | D1 | `poly` | 2 | 0,01 | 0,1 | 1 |
| 2023 | D1 | `poly` | 3 | 0,1 | `scale` | 1 |
| 2024 | D1 | `poly` | 2 | 1 | `scale` | 1 |
| 2025 | D1 | `poly` | 2 | 1 | 0,001 | 1 |
| 2026 | D1 | `poly` | 2 | 0,01 | 0,1 | 1 |

`C` điều chỉnh mức phạt lỗi; `degree` là bậc đa thức; `gamma` điều chỉnh độ nhạy/tỷ lệ trong kernel; `coef0` là thành phần hằng trong kernel. `scale` là cách thư viện tính gamma từ dữ liệu train đã xử lý. Không chọn các tham số này bằng kết quả của năm đang đánh giá. Chi tiết cấu hình thật nằm trong `runs/D1_svm_poly_<năm>/selected.json` của campaign.

## 6. Metric là gì và nên đọc số nào?

**Metric là thước đo chất lượng dự báo.** Với bài toán này, xem Macro-F1 trước, rồi khả năng nhận diện nhãn giảm và độ ổn định giữa các năm.

| Metric | Nghĩa dễ hiểu | Vai trò |
|---|---|---|
| **Precision nhãn giảm** | Trong các lần model cảnh báo giảm, bao nhiêu lần đúng? Ví dụ minh họa: cảnh báo 10 lần, đúng 4 lần → 40% | Đo báo động nhầm |
| **Recall nhãn giảm** | Trong các nhãn giảm thực tế, model tìm ra bao nhiêu? Ví dụ minh họa: có 10 lần giảm, tìm được 2 → 20% | Đo bỏ sót giảm |
| **F1 từng lớp** | Kết hợp precision và recall của lớp đó; một chỉ số cao không bù hoàn toàn được chỉ số kia quá thấp | Đo chất lượng từng lớp |
| **Macro-F1** | Trung bình F1 của ba lớp, mỗi lớp ngang trọng số; thang 0–1, cao hơn tốt hơn | Thước đo chính |
| **Balanced Accuracy** | Trung bình recall của ba lớp, không để lớp đông lấn át | Thước đo bổ sung |
| Accuracy | Tỷ lệ tất cả dự đoán đúng, mỗi phiên ngang nhau | Dễ bị lớp đi ngang đông làm đẹp số |
| Confusion matrix / ma trận nhầm lẫn | Bảng đếm nhãn thật so với nhãn model; thấy rõ giảm bị nhầm thành tăng hay đi ngang | Chẩn đoán kiểu sai |
| Support | Số mẫu thật của từng lớp | Cho biết metric dựa trên bao nhiêu dữ liệu |
| Thời gian và kích thước model | Chi phí tính toán, độ trễ và dung lượng | Đánh giá khả năng chạy trong ứng dụng |
| Log Loss | Đo chất lượng đầu ra có ngữ nghĩa xác suất, phạt các dự đoán tự tin nhưng sai | Không dùng làm tiêu chí chính ở đây vì score chưa được hiệu chỉnh |

```text
F1 = 2 × Precision × Recall / (Precision + Recall)
Macro-F1 = (F1_giảm + F1_đi_ngang + F1_tăng) / 3
```

[Định nghĩa F1 chính thức](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.f1_score.html) và [Balanced Accuracy](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.balanced_accuracy_score.html).

### Vì sao không chọn theo accuracy?

Trong kết quả trung bình theo năm:

- LightGBM với nhóm cổ phiếu/vốn hóa: accuracy **63,797%**.
- Chỉ đoán lớp đông nhất — thực tế luôn đoán đi ngang ở các fold này: accuracy **63,804%**.

Tức là nếu chỉ nhìn accuracy, model có vẻ gần như không hơn cách đoán đơn giản. Nhưng Macro-F1 là **0,4613 so với 0,2592**, vì cách đoán lớp đông nhất không nhận ra nhãn tăng/giảm. Phải xem nhiều lớp và nhiều thước đo cùng nhau.

## 7. So sánh toàn bộ model bằng tên dữ liệu dễ đọc

Các số dưới là **Macro-F1 trung bình 5 năm**; cao hơn tốt hơn. Tất cả dùng cùng ngày đánh giá, lịch train và định nghĩa nhãn. Đây là kết quả trong phạm vi cấu hình đã thử, không chứng minh một dòng thuật toán luôn tốt hơn trong mọi bài toán.

| Model | Kernel SVM | **D0 — chỉ VNINDEX** | **D1 — thêm VN30/VN100** | **D2 — thêm cổ phiếu/vốn hóa** |
|---|---|---:|---:|---:|
| LightGBM | Không áp dụng | 0,3508 | 0,4055 | **0,4613** |
| XGBoost | Không áp dụng | 0,3982 | 0,4128 | 0,4021 |
| Random Forest | Không áp dụng | 0,3973 | 0,3834 | 0,3961 |
| Cây quyết định | Không áp dụng | 0,3540 | 0,3933 | 0,3281 |
| SVM polynomial | **`poly`** | 0,3383 | 0,3851 | 0,3603 |
| MLP | Không áp dụng | 0,3324 | 0,3284 | 0,3793 |
| SVM linear | **`linear`** | 0,3233 | 0,3699 | 0,3615 |
| SVM RBF | **`rbf`** | 0,2843 | 0,3545 | 0,3698 |
| Logistic Regression | Không áp dụng | 0,3596 | 0,3386 | 0,3680 |
| GRU | Không áp dụng | 0,3642 | 0,3285 | 0,3410 |
| SVM sigmoid | **`sigmoid`** | 0,3590 | 0,2560 | 0,3039 |
| LSTM | Không áp dụng | 0,3536 | 0,3504 | 0,3297 |
| Quy tắc MA20/MA50 | Không áp dụng | 0,2890 | 0,2890 | 0,2890 |
| Đoán lớp đông nhất | Không áp dụng | 0,2592 | 0,2592 | 0,2592 |

![So sánh các model và bộ dữ liệu](../../ml/reports/team_trend_all_history_20261106/plain_analysis/comparison_plain.png)

Riêng LightGBM, thêm hai chỉ số nâng điểm từ **0,3508 lên 0,4055**; thêm nhóm cổ phiếu/vốn hóa lên **0,4613**. Đây là bằng chứng mô tả có lợi cho bộ dữ liệu bổ sung trong cấu hình này. Nó chưa tách được lợi ích riêng của vốn hóa khỏi độ rộng, độ phủ và các thuộc tính khác.

Thêm dữ liệu **không giúp mọi model**: XGBoost dùng ba chỉ số đạt **0,4128**, thêm nhóm cổ phiếu/vốn hóa còn **0,4021**; Random Forest chỉ dùng VNINDEX đạt **0,3973**, thêm hai chỉ số còn **0,3834**. Vì vậy không kết luận “càng nhiều cột càng tốt”.

Trong nhóm kernel, SVM polynomial với ba chỉ số có điểm cao nhất. Trong nhóm neural, MLP với nhóm cổ phiếu/vốn hóa cao nhất; GRU/LSTM chưa tạo được lợi thế rõ qua cấu hình đã thử. Ngân sách tìm kiếm có giới hạn, nên không kết luận các mô hình này đã được tối ưu hết khả năng.

## 8. LightGBM mạnh và yếu ở đâu?

### Không ổn định như một con số trung bình duy nhất

| Năm đánh giá | Macro-F1 của LightGBM + nhóm cổ phiếu/vốn hóa | Recall nhãn giảm |
|---|---:|---:|
| 2022 | 0,5113 | 23,4% |
| 2023 | 0,5433 | 10,0% |
| 2024 | 0,3918 | 17,2% |
| 2025 | 0,4835 | 10,7% |
| 2026 đến 30/09 | 0,3765 | 28,0% |

Điểm trung bình 0,4613 đi kèm độ lệch chuẩn giữa năm khoảng **0,0737**. Random Forest chỉ dùng VNINDEX có điểm thấp hơn, nhưng độ lệch giữa năm nhỏ hơn khoảng **0,0376**. Độ lệch chuẩn ở đây mô tả biến thiên giữa năm, không phải xác suất bảo đảm dự báo tương lai.

![Kết quả theo năm](../../ml/reports/team_trend_all_history_20261106/plain_analysis/yearly_comparison.png)

### Điểm yếu lớn: bỏ sót nhãn giảm

Để thấy số đếm thật, gộp dự đoán LightGBM dùng nhóm cổ phiếu/vốn hóa, **chỉ seed 42**, qua 1.179 ngày đánh giá:

| Nhãn thật ↓ / Model đoán → | Giảm | Đi ngang | Tăng | Tổng |
|---|---:|---:|---:|---:|
| **Giảm** | **39** | 95 | **57** | 191 |
| **Đi ngang** | 47 | **587** | 118 | 752 |
| **Tăng** | 10 | 95 | **131** | 236 |

Có **191 ngày phát dự báo mang nhãn giảm**, model chỉ nhận ra **39**, nhầm 95 thành đi ngang và 57 thành tăng. Đây là các origin của nhãn T+20 chồng lấn, **không phải 191 đợt giảm độc lập**.

Theo cách gộp toàn phiên này, recall giảm là **39/191 = 20,4%**; precision giảm là **39/96 = 40,6%**. Bảng chính ghi recall **17,9%** và precision **39,2%** vì nó trung bình từng năm với trọng số ngang nhau. Hai cách tổng hợp khác nhau; không lấy điểm gộp toàn phiên **Macro-F1 0,5077** thay cho điểm chính trung bình năm **0,4613**.

![Các kiểu dự đoán nhầm](../../ml/reports/team_trend_all_history_20261106/plain_analysis/confusion_plain.png)

### Model có dùng thông tin MA và vốn hóa không?

Trong **model fit cuối**, một số thuộc tính có tổng mức giảm hàm mất mát lớn khi được dùng chia cây (gain):

| Thuộc tính | Nghĩa | Tỷ lệ trong tổng gain model cuối, xấp xỉ |
|---|---|---:|
| `idx_vol60` | Biến động VNINDEX 60 phiên | 10,5% |
| `idx_vol20` | Biến động VNINDEX 20 phiên | 8,8% |
| `stocks_observed_count` | Số mã trong nhóm quan sát được | 7,3% |
| `stocks_top5_subset_share` | Mức tập trung vốn hóa top5 trong nhóm hợp lệ | 6,9% |
| `vn30_vol20` | Biến động VN30 20 phiên | 6,9% |
| `idx_dist_ma200` | Khoảng cách VNINDEX tới MA200 | 5,5% |
| `idx_ma50_200` | Quan hệ MA50 với MA200 | 5,2% |

Đây là mô tả bên trong một model fit trên toàn dữ liệu đã biết, **không phải phần trăm xác suất đúng, tác động nhân quả hay mức tăng F1 do từng feature**. Các biến tương quan có thể chia sẻ hoặc thay nhau nhận importance.

Đặc biệt, model dùng khá nhiều **số mã quan sát được và độ phủ vốn hóa**. Cần thử loại chúng để kiểm tra model có đang học dấu vết thay đổi dữ liệu theo thời gian thay vì tín hiệu kinh tế. Đây là hướng kiểm tra được gợi ra từ kết quả, chưa phải lỗi đã được chứng minh.

## 9. Đã kiểm tra độ chắc chắn của chênh lệch chưa?

Có phân tích bổ sung bằng cách lấy lại **các cụm 20/60 phiên liền nhau trong từng năm**, thay vì coi mỗi dòng là độc lập. Hai model được so trên cùng các ngày lấy mẫu; mỗi trường hợp lặp 2.000 lần, cố định seed model 42.

- So với cách đoán lớp đông nhất hoặc quy tắc MA, chênh Macro-F1 nghiêng dương trong hai cách chia cụm đã xét.
- So với XGBoost dùng ba chỉ số, chênh ở seed 42 khoảng **+0,0559**, khoảng 95% thăm dò với cụm 20 phiên **[+0,0148; +0,1038]**.
- So với Random Forest chỉ dùng VNINDEX, khoảng với cụm 20 phiên **[−0,0013; +0,1234]**, còn chứa 0; kết quả nhạy với cách lấy cụm. Chưa thể nói ưu thế so với đối chứng này đã được xác lập chắc chắn.

Đây là kiểm tra thăm dò **sau khi đã xem bảng model**, chỉ một seed và chưa hiệu chỉnh việc chọn từ nhiều ứng viên. Không gọi các khoảng này là chứng minh độc lập cho model thắng hay cam kết kết quả tương lai. Chi tiết ở [analysis.json](../../ml/reports/team_trend_all_history_20261106/plain_analysis/analysis.json).

## 10. Nếu tiếp tục, nên làm gì trước?

1. **Giữ LightGBM với bộ dữ liệu đầy đủ làm ứng viên nghiên cứu chính**, giữ Random Forest/VNINDEX làm đối chứng gọn. Không tự thay ensemble đang triển khai bằng một model đơn lẻ chỉ dựa bảng này.
2. **Ưu tiên khả năng nhận diện giảm.** Chốt yêu cầu precision/recall phù hợp mục tiêu trước, rồi thử trọng số lỗi hoặc ngưỡng quyết định trong train/validation. Không sửa ngưỡng bằng cách nhìn kết quả đánh giá cuối.
3. **Làm thí nghiệm bỏ từng nhóm tín hiệu:** bỏ vốn hóa, bỏ độ rộng, bỏ số mã/độ phủ, bỏ MA. Cùng ngày, cùng quy trình, để biết nhóm nào đóng góp thật và nhóm nào chỉ phản ánh lịch sử dữ liệu.
4. **So train dài từ 2006 với cửa sổ gần hơn** trên cùng ngày đánh giá. Dữ liệu dài có thể hữu ích hoặc làm model khó thích nghi; lượt hiện tại chưa trả lời riêng câu hỏi này.
5. **Khóa model rồi ghi dự báo trên dữ liệu mới**, đợi đủ 20 phiên để chấm. Lịch sử trong repo đã được xem nhiều lần; không đặt lại tên giai đoạn cũ thành test mới.
6. **Đánh giá chia vốn riêng:** dùng cùng quy tắc tín hiệu → tỷ trọng, tài sản mua được, phí/thuế, trượt giá và chậm thực hiện; chấm lợi suất ròng, Sharpe, drawdown, turnover và so với SAA. Lượt này chưa có kết quả đó.

Vốn hóa lịch sử chưa được xác minh đầy đủ thời điểm công bố/vintage; điều chỉnh corporate actions và tập mã từng thời kỳ còn hạn chế. Vì vậy kết quả hiện là **benchmark hồi cứu trên bundle đã có**, không phải bằng chứng đã sẵn sàng giao dịch thực tế.

## 11. Cấu hình model cuối và các tệp để nhóm kiểm tra

Model cuối của ứng viên LightGBM được fit đến **28/10/2026** trên 5.108 mẫu đã có nhãn. Cấu hình chọn trong validation của fold cuối:

| Tham số | Giá trị | Nghĩa |
|---|---:|---|
| `n_estimators` | 100 | 100 vòng boosting; với 3 lớp, LightGBM tạo cây cho từng lớp trong mỗi vòng |
| `num_leaves` | 15 | Giới hạn số lá của mỗi cây |
| `learning_rate` | 0,02 | Mức cập nhật từ mỗi vòng học |
| `min_child_samples` | 100 | Giới hạn tối thiểu mẫu theo thiết lập của lá |
| `reg_lambda` | 20 | Phạt L2 để hạn chế độ phức tạp |

Các seed LightGBM cho cùng kết quả trong lượt này vì cấu hình chạy xác định và không dùng lấy mẫu ngẫu nhiên tạo khác biệt. Ba seed trùng nhau **không tạo thêm ba kiểm định độc lập**.

Tốc độ suy luận model trong batch đánh giá trung bình khoảng **0,036 ms/mẫu** trên máy thử nghiệm; chưa gồm tạo feature, gọi API, mạng hay DB. Không suy ra latency đầu-cuối của ứng dụng từ số này.

| Tệp | Dùng để |
|---|---|
| [Bảng xếp hạng dễ đọc](../../ml/reports/team_trend_all_history_20261106/plain_analysis/readable_metrics.csv) | Tên đầy đủ của model/bộ dữ liệu, metric chính và tốc độ |
| [Điểm từng năm](../../ml/reports/team_trend_all_history_20261106/plain_analysis/yearly_metrics.csv) | Xem biến thiên theo giai đoạn |
| [42 kết quả tổng hợp gốc](../../ml/reports/team_trend_all_history_20261106/summary.csv) | Đối chiếu bảng chính |
| [450 bản ghi metric gốc](../../ml/reports/team_trend_all_history_20261106/metrics.csv) | Truy vết model/năm/seed và cấu hình |
| [Audit kết quả](../../ml/reports/team_trend_all_history_20261106/VERIFICATION.json) | Kiểm tra số lượng, ngày đánh giá, nhãn đáo hạn, nạp lại artifact và metric |
| [Độ phủ từng mã](../../ml/reports/team_trend_all_history_20261106/source_coverage.csv) | Mã nào bắt đầu từ năm nào, có bao nhiêu dòng |
| [Danh sách thuộc tính](../../ml/reports/team_trend_all_history_20261106/features.json) | Tên cột thật trong từng bộ dữ liệu |
| [Thông tin model LightGBM cuối](../../ml/reports/team_trend_all_history_20261106/final_refits/D2_lightgbm_seed42/receipt.json) | Ngày dữ liệu, mẫu train, tham số và hash artifact |
| [Code phân tích báo cáo](../../ml/evaluation/explain_team_trend_results.py) | Tái lập bảng, biểu đồ, importance và kiểm tra bất định |

Trong audit, 42 model đại diện được nạp lại để đối chiếu nhãn đã lưu, và cả 90 model fit cuối được kiểm tra hash/mẫu train/nạp lại. Các kiểm tra này xác nhận tính nhất quán tính toán; **PASS không có nghĩa đã xác nhận hiệu quả kinh tế hoặc dữ liệu point-in-time hoàn hảo**.

Tái tạo các bảng và hình từ kết quả đã có, không train lại:

```bash
python3 ml/evaluation/explain_team_trend_results.py \
  --campaign ml/reports/team_trend_all_history_20261106
```
