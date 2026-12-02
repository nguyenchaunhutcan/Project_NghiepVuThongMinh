# Hướng dẫn hiểu và bảo vệ mô hình dự báo VN-Index — từ những khái niệm đầu tiên

> Tài liệu dành cho người chưa học tài chính hoặc học máy. Hãy đọc theo thứ tự, không cần học thuộc công thức trước khi hiểu câu hỏi mà nó giải quyết.
>
> Các ví dụ số ghi “minh họa” là số tự đặt để giải thích, không phải kết quả dự báo thật. Số liệu dự án được đối chiếu với file dữ liệu, `feature_groups.json`, báo cáo JSON và code hiện có khi sửa tài liệu ngày 09/11/2026. Đây là giải thích hệ thống, không phải khuyến nghị mua bán.

> **Cập nhật đa kỳ hạn ngày 11/11/2026:** phần công thức và benchmark trong tài liệu này chủ yếu giải thích T20. Hai bản T60/T120 được train riêng bằng [train_vnindex_long_horizons.py](train_vnindex_long_horizons.py), có [báo cáo riêng](reports/multihorizon_ensemble_20261111/REPORT.md) và [hướng dẫn server](deployment/vnindex_multihorizon_20261111/README.md). Không dùng điểm 60,33%/64,68% của benchmark T20 cho T60/T120 hoặc tự gán cho graph ONNX T20 khác cấu hình. Với kỳ hạn H, thay giá tương lai bằng `Close_(t+H)` và ngưỡng bằng `std20 × sqrt(H)`; phải tạo lại nhãn, loại nhãn chưa hoàn thành, train và đánh giá lại.

## Cách đọc tài liệu

- Lượt đầu: đọc mục 1–7 để hiểu dữ liệu, nhãn, lợi suất, logarit và D0–D6.
- Lượt hai: đọc mục 8–12 để hiểu train, tổ hợp và đánh giá.
- Khi chuẩn bị báo cáo: đọc mục 13–16 về giới hạn, triển khai, câu hỏi bảo vệ và bản đồ code.
- Khi quên một từ: tra bảng thuật ngữ ở mục 17.

Mỗi công thức chính được giải thích theo thứ tự: **cần trả lời gì → ký hiệu là gì → đưa số nào vào → tính thử → vì sao dùng → giới hạn**.

| Mở phần cần đọc | Liên kết |
|---|---|
| 1 | [Bắt đầu](#bat-dau) |
| 2 | [Close_t, t và các ký hiệu](#ky-hieu) |
| 3 | [Lợi suất và logarit](#loi-suat-logarit) |
| 4 | [Sigma và cách tạo nhãn](#tao-nhan) |
| 5 | [Nguồn và thời gian dữ liệu](#nguon-du-lieu) |
| 6 | [D0-D6](#cac-bo-d) |
| 7 | [Kiến trúc tổ hợp](#kien-truc) |
| 8 | [Đọc Macro-F1](#doc-ket-qua) |
| 9 | [Tra thuật ngữ](#thuat-ngu) |

<a id="bat-dau"></a>

## 1. Trước hết: hệ thống đang cố trả lời câu hỏi nào?

VN-Index là chỉ số mô tả diễn biến của thị trường cổ phiếu trên HOSE. Giá trị chỉ số được đo bằng **điểm**, không phải số tiền bạn trực tiếp nhận được. Ví dụ VN-Index từ 1.000 lên 1.050 điểm là chỉ số tăng 5%; không có nghĩa mọi cổ phiếu đều tăng 5%.

**Phiên giao dịch** là một ngày thị trường có giao dịch. “20 phiên sau” không phải “20 ngày lịch sau”: thứ Bảy, Chủ nhật và ngày nghỉ không được đếm như phiên giao dịch.

Câu hỏi của dự án:

> Sau khi có thông tin của phiên hôm nay, xu hướng VN-Index tính từ hôm nay đến 20 phiên tiếp theo thuộc loại nào?

| Tên | Mã nhãn `label`/`prediction` | Ý nghĩa chính xác trong bài toán | Mã tín hiệu `signal` |
|---|---:|---|---:|
| Bear | 0 | Lợi suất cuối kỳ giảm vượt ngưỡng âm | -1 |
| Sideway | 1 | Lợi suất cuối kỳ nằm trong hai ngưỡng | 0 |
| Bull | 2 | Lợi suất cuối kỳ tăng vượt ngưỡng dương | +1 |

Các số 0, 1, 2 chỉ là mã cho ba loại đáp án, không phải mức tăng giảm. `signal` dùng cách mã hóa khác; đừng nhầm `label=0` với `signal=0`.

**Sideway không có nghĩa giá đứng yên hoặc cả 20 phiên đều yên ắng.** Nhãn chỉ xét mức thay đổi giữa hai đầu kỳ; bên trong khoảng đó thị trường vẫn có thể lên xuống mạnh.

## 2. Một mẫu dữ liệu, đầu vào và nhãn là gì?

### 2.1. Một dòng = một ngày của VN-Index

Tưởng tượng một bảng Excel. Mỗi hàng mô tả thị trường tại một ngày. Mỗi cột chứa một loại thông tin.

| Ngày | Tăng giảm 20 phiên vừa qua | Tỷ lệ cổ phiếu tăng hôm nay | Thông tin khác đã biết | Nhãn xác định sau 20 phiên |
|---|---:|---:|---|---|
| A | +3% | 70% | … | Bull |
| B | -4% | 25% | … | Bear |
| C | +1% | 48% | … | Sideway |

Bảng trên chỉ minh họa. Không có quy tắc chắc chắn rằng cứ 70% cổ phiếu tăng là tương lai Bull.

- **Đầu vào (input), ký hiệu X:** thông tin máy được xem để dự đoán.
- **Đặc trưng (feature):** một cột thông tin đầu vào, thường là con số tính từ dữ liệu gốc.
- **Nhãn (label/target), ký hiệu y:** đáp án dùng dạy và chấm máy.
- **Mẫu (sample):** một ngày cùng các cột và đáp án tương ứng khi đáp án đã có.

Mẹo phân biệt: **20 phiên vừa qua là quá khứ đã biết → có thể làm đầu vào. Kết quả 20 phiên sắp tới là điều cần đoán → dùng tạo nhãn khi đã đủ thời gian.**

119 cổ phiếu là nguồn thông tin mô tả thị trường. Bài toán này không có 119 nhãn tương ứng 119 mã; đối tượng dự báo là VN-Index.

### 2.2. Train và dự báo khác nhau thế nào?

**Train (huấn luyện):** đưa nhiều cặp “đầu vào lịch sử → đáp án lịch sử” để thuật toán học quan hệ.

**Dự báo/inference:** đưa đầu vào của ngày mới cho model đã học; chưa đưa đáp án vì chưa biết.

**Model (mô hình):** kết quả đã học, chẳng hạn các cây và giá trị ở các lá. **Thuật toán** là cách tạo ra model, chẳng hạn LightGBM.

```text
Khi train:   X lịch sử + y lịch sử → thuật toán học → model đã train
Khi dự báo:  X hôm nay + model đã train → nhãn dự đoán
Sau 20 phiên: có nhãn thật → đối chiếu với nhãn đã dự đoán
```

### 2.3. Phân biệt bốn thứ thường bị gọi chung là “tham số”

| Loại | Ví dụ | Nguồn gốc |
|---|---|---|
| Dữ liệu gốc | Điểm đóng cửa, khối lượng, tiêu đề tin | Thu thập từ nguồn |
| Đặc trưng | RSI, lợi suất 20 phiên, tỷ lệ mã tăng | Code tính từ dữ liệu gốc |
| Cấu hình/siêu tham số | Số cây, số lá, kỳ hạn 20 phiên, KNN lấy 110 ngày | Người xây hệ thống chọn và đánh giá |
| Tham số học được | Ngưỡng chia và giá trị lá của cây | Thuật toán học trên Train |

Trọng số kết hợp các model và ngưỡng R1–R3 cũng là các lựa chọn của hệ thống; không phải hằng số tự nhiên của thị trường.

<a id="ky-hieu"></a>

## 3. Đọc các ký hiệu trước khi đọc công thức

### 3.1. Open, High, Low, Close, Volume là gì?

| Tên cột | Nghĩa | Ví dụ minh họa |
|---|---|---:|
| Open | Giá/điểm mở cửa phiên | 1.000 |
| High | Giá/điểm cao nhất phiên | 1.025 |
| Low | Giá/điểm thấp nhất phiên | 995 |
| Close | Giá/điểm đóng cửa phiên | 1.010 |
| Volume | Khối lượng giao dịch theo định nghĩa và đơn vị của nguồn | 800 triệu cổ phiếu |

Năm tên này viết tắt là **OHLCV**. Với cổ phiếu, giá có thể là đồng/cổ phiếu; với VN-Index, `Close` là điểm chỉ số. Không được trộn đơn vị hoặc mặc định mọi nguồn giá đều được điều chỉnh giống nhau.

### 3.2. Chữ t không phải một con số phải nhập thêm

`t` là vị trí của phiên đang xét trên lịch giao dịch.

| Ký hiệu | Đọc thành lời | Minh họa |
|---|---|---|
| `Close_t` hoặc C_t | Điểm đóng cửa phiên đang xét | Hôm nay 1.000 điểm |
| `Close_(t-1)` | Điểm đóng cửa phiên liền trước | Hôm qua 990 điểm |
| `Close_(t-20)` | Điểm đóng cửa cách đây 20 phiên | Dữ liệu quá khứ |
| `Close_(t+20)` | Điểm đóng cửa sau 20 phiên | Hôm nay chưa biết |
| r_t | Lợi suất logarit một phiên | Tính từ Close_t và Close_(t-1) |
| R | Lợi suất logarit cả kỳ 20 phiên tương lai | Dùng tạo đáp án |
| σ (sigma) | Ngưỡng biến động quy đổi cho kỳ hạn dự báo | Tính từ lợi suất quá khứ |
| y_t | Nhãn của mẫu ngày t | 0, 1 hoặc 2 |
| z_t | Lợi suất tương lai chia cho σ | Mục tiêu dạng số liên tục |
| \hat y, \hat z | Dự đoán của máy | Dấu mũ phân biệt với giá trị thật |

`Close_t` là ký hiệu toán học, trong code thường là cột `Close` tại dòng tương ứng. Bạn không phải tạo một tham số mang tên “t” để nhập bằng tay.

### 3.3. Những phép toán sẽ gặp

| Ký hiệu/tên | Nghĩa |
|---|---|
| `Σ` / sum | Cộng nhiều giá trị |
| `√` / sqrt | Căn bậc hai; √20 ≈ 4,472 |
| `\|x\|` / abs | Trị tuyệt đối: bỏ dấu âm; abs(-3) = 3 |
| mean | Trung bình cộng |
| median | Trung vị: giá trị giữa sau khi sắp xếp |
| std / StdDev | Độ lệch chuẩn: đo độ phân tán quanh trung bình |
| ln / log tự nhiên | Phép logarit cơ số e, giải thích ở mục 4 |
| max, min | Giá trị lớn nhất, nhỏ nhất |
| argmax | Vị trí/lớp có điểm lớn nhất |
| clip(x, a, b) | Chặn x trong khoảng a đến b |
| shift(1) | Lấy giá trị của phiên trước đặt vào dòng hiện tại |
| rolling(20) | Tính trên cửa sổ 20 dòng gần nhất |

**Đổi phần trăm:** 1% = 0,01; 5% = 0,05; 0,55% = 0,0055. Nếu đầu vào tính toán dùng số thập phân thì không được nhập 5 thay cho 5%.

<a id="loi-suat-logarit"></a>

## 4. Lợi suất là gì? Vì sao lại dùng logarit?

### 4.1. Bắt đầu bằng mức tăng giảm dễ hiểu nhất

**Lợi suất (return)** ở đây là mức thay đổi tương đối của giá/chỉ số giữa hai thời điểm. Nó cho biết tăng giảm bao nhiêu so với giá trị ban đầu. Không đồng nhất lợi suất chỉ số với lợi nhuận thực nhận sau phí, thuế, cổ tức hoặc chiến lược giao dịch.

Nếu chỉ biết “tăng 10 điểm” thì chưa đủ: từ 100 lên 110 là tăng 10%, còn từ 1.000 lên 1.010 chỉ tăng 1%.

**Công thức lợi suất đơn:**

$$q = \frac{C_{mới}}{C_{cũ}} - 1$$

- C_mới: giá/điểm cuối khoảng đang tính.
- C_cũ: giá/điểm đầu khoảng đang tính, phải dương trong các ví dụ này.
- q: lợi suất dạng số thập phân.

Thay 1.010 và 1.000 vào:

$$q = 1010/1000 - 1 = 0,01 = 1\%$$

Trong code, nhiều cột đầu vào như `idx_ret20` dùng **lợi suất đơn**, cụ thể `Close / Close.shift(20) - 1`.

### 4.2. Logarit là thao tác gì?

Số e xấp xỉ 2,71828. `ln(x)` trả lời: **phải nâng e lên số mũ bao nhiêu để được x?**

Ví dụ `ln(1)=0` vì e^0=1. `ln(1,01)≈0,00995` vì e^0,00995≈1,01. Bạn dùng hàm `ln` trên máy tính hoặc `np.log` trong Python, không cần tự giải số mũ bằng tay.

Với tỷ số giá dương:

- Giá mới / giá cũ > 1 → ln dương → giá tăng.
- Tỷ số = 1 → ln bằng 0 → hai đầu kỳ bằng nhau.
- Tỷ số < 1 → ln âm → giá giảm.

### 4.3. Lợi suất logarit một phiên

**Cần trả lời:** phiên hôm nay tăng giảm tương đối thế nào?

$$r_t = \ln\left(\frac{Close_t}{Close_{t-1}}\right)$$

Đưa vào **hai điểm đóng cửa liên tiếp**, không đưa khối lượng hay RSI vào công thức này.

Ví dụ hôm qua 1.000, hôm nay 1.010:

1. Chia 1.010 cho 1.000, được 1,01.
2. Bấm ln(1,01), được khoảng 0,00995.
3. Đây là lợi suất logarit; nhân 100 để biểu diễn theo thang phần trăm log, khoảng 0,995%.

| Giá cũ → giá mới | Lợi suất đơn | Lợi suất logarit |
|---|---:|---:|
| 1.000 → 1.010 | +1% | ≈ +0,00995 |
| 1.000 → 990 | -1% | ≈ -0,01005 |
| 1.000 → 1.000 | 0% | 0 |

**Không gọi 0,00995 là mức tăng đơn chính xác 0,995%.** Mức tăng đơn ở ví dụ vẫn là 1%; hai cách biểu diễn chỉ gần nhau khi biến động nhỏ.

### 4.4. Vì sao dùng logarit thay vì luôn dùng lợi suất đơn?

Lợi suất nhiều phiên được tạo bằng **nhân các tỷ số giá**. Logarit biến phép nhân thành phép cộng, nên lợi suất log của từng phiên cộng lại bằng lợi suất log cả kỳ.

Ví dụ 1.000 → 1.100 → 990:

- Lợi suất đơn hai phiên: +10% và -10%. Cộng ra 0% sẽ sai, vì cuối cùng còn 990, tức giảm 1% so với 1.000.
- Lợi suất log: ln(1,1) ≈ 0,09531; ln(0,9) ≈ -0,10536.
- Cộng lại: -0,01005 = ln(990/1000), đúng với cả kỳ.

Đây là lý do tiện dùng log-return khi gộp nhiều phiên và ước lượng biến động. **Dùng log không làm dữ liệu hết nhiễu hay bảo đảm dự báo đúng hơn.** Dự án dùng cả lợi suất đơn cho một số đặc trưng và lợi suất log cho nhãn/biến động, nên phải đọc đúng từng cột.

Muốn đổi lợi suất log R về lợi suất đơn: `q = exp(R) - 1`, trong đó `exp(R)=e^R`. Ví dụ R=0,08 tương ứng tăng đơn khoảng 8,33%, không phải chính xác 8%.

<a id="tao-nhan"></a>

## 5. Biến động, sigma và nhãn được tạo như thế nào?

### 5.1. Biến động khác với tăng giảm

**Biến động (volatility)** đo mức dao động của lợi suất, không trực tiếp cho biết thị trường sẽ tăng hay giảm.

- Chuỗi A: lợi suất các phiên sát 0%, dao động nhẹ.
- Chuỗi B: xen kẽ tăng mạnh và giảm mạnh, dù trung bình có thể cũng gần 0%.

B biến động lớn hơn A. Độ lệch chuẩn giúp lượng hóa khác biệt này.

### 5.2. Độ lệch chuẩn tính gì?

Với n lợi suất r_1,…,r_n:

$$\bar r = \frac{r_1+\cdots+r_n}{n}, \qquad s = \sqrt{\frac{\sum_{i=1}^{n}(r_i-\bar r)^2}{n-1}}$$

| Ký hiệu | Nghĩa |
|---|---|
| n | Số lợi suất trong cửa sổ; dự án dùng 20 cho ngưỡng nhãn |
| r_i | Lợi suất log của phiên thứ i trong cửa sổ |
| r̄ | Lợi suất trung bình của cửa sổ |
| r_i - r̄ | Phiên đó lệch trung bình bao nhiêu |
| Bình phương | Độ lệch âm và dương không triệt tiêu nhau |
| n-1 | Cách tính độ lệch chuẩn mẫu, tương ứng `ddof=1` trong code |
| Căn bậc hai | Đưa kết quả về cùng đơn vị với lợi suất |

Ví dụ nhỏ chỉ để hiểu phép tính: ba lợi suất -0,01; 0; +0,01 có trung bình 0. Tổng bình phương độ lệch là 0,0002. Chia cho 3-1 được 0,0001; lấy căn được 0,01, tức độ lệch chuẩn 1% mỗi phiên. Dự án thực tế dùng 20 lợi suất, không dùng ba giá trị này.

Để có 20 lợi suất một phiên, cần 21 điểm đóng cửa liên tiếp. Đầu vào của `std` là **lợi suất**, không phải các mức điểm VN-Index.

### 5.3. Vì sao nhân căn 20?

Ta vừa đo độ biến động một phiên, nhưng muốn đặt ngưỡng cho một kỳ 20 phiên:

$$\sigma_{t,20} = s_t\sqrt{20}$$

- s_t: độ lệch chuẩn của 20 lợi suất log gần nhất, kết thúc tại phiên t.
- 20 dưới dấu căn: kỳ hạn muốn dự báo.
- σ_t,20: `horizon_sigma`, thang biến động dùng cho kỳ hạn đó.

Hai số 20 mang hai vai trò: **cửa sổ ước lượng quá khứ** và **kỳ hạn tương lai**. Dự án chọn chúng bằng nhau, nhưng về nguyên tắc có thể chọn khác nhau.

Ví dụ s_t=0,01:

$$\sigma_{t,20}=0,01\times4,4721\approx0,04472$$

Vì sao không nhân 20? Khi các lợi suất không tương quan và có phương sai tương đương, phương sai của tổng tăng theo số phiên; độ lệch chuẩn là căn của phương sai nên tăng theo căn số phiên. Đây là **quy đổi gần đúng dựa trên giả định**, không phải định luật luôn đúng với thị trường.

Ngưỡng này không phải cam kết “giá sẽ nằm trong khoảng đó với xác suất 68%”: muốn nói vậy cần thêm giả định phân phối mà ta chưa chứng minh.

### 5.4. Lợi suất tương lai dùng tạo đáp án

$$R_{t\to t+20}=\ln\left(\frac{Close_{t+20}}{Close_t}\right)$$

- Close_t: điểm đóng cửa ngày lập mẫu, đã biết lúc dự báo.
- Close_(t+20): điểm đóng cửa sau 20 phiên, chưa biết lúc dự báo.
- R: `future_log_return`, dùng tạo nhãn/chấm điểm, không được đưa vào X.

Công thức giống log-return một phiên, chỉ khác hai đầu kỳ cách nhau 20 phiên.

### 5.5. So sánh R với ngưỡng để tạo y

| Điều kiện | Nhãn |
|---|---|
| R < -σ | y=0, Bear |
| -σ ≤ R ≤ +σ | y=1, Sideway |
| R > +σ | y=2, Bull |

Dấu bằng thuộc Sideway theo code hiện tại. Nếu thiếu giá tương lai hoặc σ không hợp lệ thì nhãn bị để thiếu, không tự gán Sideway.

**Ví dụ xuyên suốt:** hôm nay Close=1.000 và s=0,01 nên σ≈0,04472.

| Sau 20 phiên | R tính được | So sánh | Nhãn |
|---:|---:|---|---|
| 1.080 | ln(1080/1000)≈0,07696 | >0,04472 | Bull |
| 1.020 | ln(1020/1000)≈0,01980 | Trong hai ngưỡng | Sideway |
| 930 | ln(930/1000)≈-0,07257 | <-0,04472 | Bear |

Nếu muốn xem ngưỡng bằng điểm: ngưỡng trên là `1000×exp(0,04472)≈1045,73`; ngưỡng dưới là `1000×exp(-0,04472)≈956,26`. Vì dùng log nên ngưỡng phần trăm đơn không đối xứng hoàn toàn.

**Vì sao không cố định ±5%?** Cùng một mức tăng có thể đáng kể ở thị trường yên ắng nhưng nhỏ so với dao động thường gặp ở giai đoạn bất ổn. Ngưỡng theo σ cho phép định nghĩa “vượt ngưỡng” tương đối với bối cảnh biến động. Đó là lựa chọn định nghĩa bài toán, không phải chứng minh ngưỡng này tối ưu cho mọi mục tiêu.

### 5.6. Mục tiêu z của nhánh hồi quy

$$z_t=R_{t\to t+20}/\sigma_{t,20}$$

Đưa vào R và σ của cùng mẫu. Ví dụ R=0,08, σ=0,04 → z=2: tăng tương đương hai lần ngưỡng. R=-0,06, σ=0,04 → z=-1,5.

Phân loại chỉ học ba mã đáp án. Hồi quy học con số liên tục nên phân biệt được mức vượt ngưỡng. Trong các đoạn train liên quan, code chặn z trong [-4,5; 4,5] để giảm ảnh hưởng giá trị cực đoan. Chặn làm mất bớt thông tin đuôi; không phải giữ nguyên toàn bộ biên độ.

<a id="nguon-du-lieu"></a>

## 6. Dữ liệu gốc lấy từ đâu và từ năm nào?

### 6.1. Không phải mọi cột đều có đủ 20 năm

Trục chính là **5.187 phiên VN-Index, 03/01/2006–28/10/2026**. Dữ liệu bổ sung được nối theo ngày. Nguồn bắt đầu muộn hoặc thiếu phiên tạo ra ô thiếu, không được bịa dữ liệu quá khứ bằng thông tin tương lai.

| Nhóm | Dữ liệu | Khoảng bao phủ/ghi chú | Nguồn và nơi kiểm tra |
|---|---|---|---|
| Chỉ số trong nước | VNINDEX | 03/01/2006–28/10/2026 | `nmquan`, có đối chiếu DNSE theo `coverage.csv` |
| Chỉ số trong nước | VN30 | 06/02/2012–28/10/2026 | `nmquan`, có đối chiếu DNSE |
| Chỉ số trong nước | VN100 | 27/01/2014–28/10/2026 | TradingView `HOSE:VN100` |
| ETF và chỉ số quy mô | E1VFVN30, VNMID, VNSML | Nguồn bổ sung; không mặc định có đủ từ 2006 | Xem đường dẫn trong `compute_etf_and_size_indices` |
| Cổ phiếu | Kho 119 mã, giá OHLCV | Mỗi mã có ngày đầu/cuối khác nhau | `data/team_vnindex_2006_20261029/coverage.csv` và `prices/` |
| Vốn hóa, cấu trúc giao dịch | Vốn hóa lịch sử 76 mã theo tài liệu nguồn; khớp lệnh, thỏa thuận, trần/sàn | Vốn hóa nhiều mã bắt đầu 15/12/2017; giao dịch có khoảng riêng theo mã | VNDirect; `archive/vnindex_capital/`, cột coverage và file từng mã |
| Quốc tế | S&P 500, Nasdaq, VIX, US10Y, US3M, DXY, EEM, Nikkei, Hang Seng, KOSPI, Shanghai, vàng, dầu, đồng, USD/VND | CSV hiện tại phần lớn 03/01/2005–30/10/2026; Nikkei/Shanghai bắt đầu 04/01/2005 | Yahoo Finance Chart API, `data/external_2006_2026/yahoo_*.csv` |
| Định giá | P/E, P/B, P/S, tỷ suất cổ tức, tỷ lệ trên MA | Bảng tổng hợp 15/12/2017–06/11/2026; mỗi cột có thể có ô thiếu | VNDirect API `ratios`, `vnd_vnindex_ratios.csv` |
| Tin tức | Tiêu đề, tóm tắt, thời điểm, nhóm tin | Tổng thể 2016–2026, chi tiết bên dưới | VNDirect API `news`, `vnd_news_archive.json.gz` |

`nmquan` là tên nguồn được ghi trong metadata của kho giá. Đừng tự đổi thành tên một nguồn chính thức khác nếu chưa có bằng chứng. “Đối chiếu” cũng không có nghĩa đã xác minh mọi giá trị ở mọi phiên.

Thêm mã đã rời rổ/hủy niêm yết giúp **giảm thiên lệch sống sót**: nếu chỉ nhìn các mã còn tồn tại hôm nay, lịch sử có thể trông tốt hơn thực tế. Tuy nhiên, chưa đủ để khẳng định xóa sạch thiên lệch; còn cần thành phần rổ đúng từng thời điểm, trạng thái niêm yết và chất lượng dữ liệu lịch sử.

### 6.2. Tin tức cụ thể gồm gì?

File lưu trữ hiện tại có **15.665 bản ghi**, không khớp con số 18.230 trong bản hướng dẫn cũ.

| Nhóm API | Ý nghĩa | Ngày đăng sớm nhất–muộn nhất | Bản ghi |
|---|---|---|---:|
| `analytic_report` | Báo cáo phân tích, chiến lược, sự kiện | 15/01/2016–06/11/2026 | 2.638 |
| `daily_report` | Bản tin nhận định hằng ngày, như La bàn thị trường | 02/01/2020–06/11/2026 | 1.562 |
| `macro_news` | Nhóm tin vĩ mô | 21/11/2025–07/11/2026 | 4.646 |
| `stock_news` | Nhóm tin thị trường do nguồn phân loại | 26/05/2025–19/06/2026 | 3.997 |
| `company_news` | Tin doanh nghiệp | 05/09/2025–07/11/2026 | 2.822 |
| Tổng | | | 15.665 |

Đây là min/max ngày của bản ghi đã tải, không phải chứng nhận đủ mọi bài trong khoảng đó. Code giới hạn số trang theo nhóm và loại trùng theo ngày, tiêu đề. Tin mới nhất có thể muộn hơn ngày cuối bảng model; tin muộn không được nối ngược về quá khứ.

Nguồn truy xuất: `https://api-finfo.vndirect.com.vn/v4/news`. Nguồn định giá: endpoint `/v4/ratios` trên cùng máy chủ. Code truy vấn tin có `locale:VN`, `newsGroup`, phân trang và sắp theo ngày đăng.

File tin lưu `newsDate`, `newsTime`, `newsGroup`, `newsType`, `tagCodes`, `newsTitle`, `newsAbstract`. Không lưu toàn văn, tên tác giả hoặc URL gốc trong danh sách trường này. Lấy qua VNDirect không có nghĩa mọi bài đều do VNDirect viết.

### 6.3. Máy xử lý tin như thế nào?

**Sentiment** nghĩa là sắc thái tích cực/tiêu cực của văn bản theo cách chấm điểm đã chọn. Code hiện tại dùng **từ điển từ khóa**, không dùng mô hình ngôn ngữ như BERT để đọc toàn văn.

1. Ghép tiêu đề và tóm tắt, chuyển chữ thường.
2. Kiểm tra các từ/cụm tích cực như “khởi sắc”, “mua ròng”, “phục hồi”.
3. Kiểm tra các từ/cụm tiêu cực như “rủi ro”, “bán tháo”, “thua lỗ”.
4. Mỗi từ/cụm trong từ điển được tính một lần nếu xuất hiện; không đếm mọi lần lặp của nó.
5. Điểm bài = số từ/cụm tích cực khớp - số từ/cụm tiêu cực khớp.
6. Gộp các bài theo ngày thành số tin, tổng điểm và điểm trung bình.

Ví dụ khớp 3 cụm tích cực, 1 cụm tiêu cực → điểm +2. Các cụm có thể chồng lấn và câu phủ định có thể bị hiểu sai; đây là đặc trưng thô có nhiễu.

Cột `news_bull_ratio` tính:

$$b=(P+1)/(P+N+2)$$

- P: tổng lượt khớp từ khóa tích cực trong ngày.
- N: tổng lượt khớp từ khóa tiêu cực trong ngày.
- Cộng 1 vào tử và 2 vào mẫu để làm trơn, tránh chia 0 và bớt cực đoan khi ít thông tin.

Ví dụ P=3, N=1 → b=4/6≈0,667. **Đây không phải xác suất thị trường tăng 66,7%, cũng không phải tỷ lệ số bài tích cực.**

<a id="cac-bo-d"></a>

## 7. D0–D6: máy được xem những cột nào?

### 7.1. Đây là tên bộ cột, không phải nhãn

Cùng một mẫu ngày t có thể được lấy các tập cột khác nhau để train các model khác nhau. Các bộ chồng lấn, không phải các chặng bắt buộc chạy tuần tự.

| Bộ | Số cột trong `feature_groups.json` | Nội dung bổ sung | Câu hỏi muốn kiểm tra |
|---|---:|---|---|
| D0 | 32 | Giá/khối lượng VN-Index và chỉ báo tính từ đó | Chỉ thông tin chỉ số chính dự báo được đến đâu? |
| D1 | 52 | D0 + VN30, VN100 | Các nhóm chỉ số khác có bổ sung thông tin? |
| D2 | 72 | D1 + độ rộng cổ phiếu, vốn hóa | Đà tăng lan rộng hay tập trung vài mã lớn? |
| D3_shock_cross | 152 | D2 + sốc, phân tán, thanh khoản, ngành, ETF, Mid/Small | Cấu trúc và áp lực giao dịch thế nào? |
| D4_omnibus | 243 | D3 + quốc tế, định giá, tin tức, lịch | Bối cảnh bên ngoài có giúp dự báo? |
| D5_curated | 233 | D4 bỏ 10 cột theo quy tắc chọn lọc | Bỏ một số cột ngắn hạn có giảm nhiễu? |
| D6_ultra | 257 | D5 + 24 cột bổ sung có trong file cấu hình hiện tại | Mức thay đổi và tương tác có giúp thêm? |

Các con số trên lấy từ file cấu hình đã lưu. **Hợp các bộ có 267 tên cột khác nhau**, bằng 243 cột D4 cộng 24 cột mới của D6. D6 chỉ có 257 vì không giữ 10 cột D4 đã bị loại. Không cộng 32+52+72+… vì rất nhiều cột trùng nhau.

Đây là cách giải thích 257 và 267: **257 thuộc một bộ; 267 là đầu vào chung phục vụ nhiều bộ trong tổ hợp.** D0 làm bộ cơ sở so sánh; tổ hợp cuối không có nhánh D0 riêng.

### 7.2. Những cột giá cơ bản: nghĩa, số đưa vào và mục đích

Các ví dụ dưới đây minh họa công thức trong code, không phải tín hiệu mua bán chắc chắn.

**Lợi suất quá khứ `idx_ret20`:** `Close_t / Close_(t-20) - 1`. Hôm nay 1.050, cách 20 phiên 1.000 → 0,05. Cần nó để mô tả xu hướng vừa xảy ra. `ret1`, `ret5`, `ret10`, `ret60` đổi khoảng lùi tương ứng.

**MA — Moving Average, trung bình động:** MA20 là trung bình 20 điểm đóng cửa gần nhất, gồm phiên đang xét. Ví dụ MA20=1.000 nghĩa là nền giá trung bình của cửa sổ đó là 1.000 điểm. MA50/MA200 dùng cửa sổ dài hơn nên thường phản ứng chậm hơn.

**Khoảng cách đến MA:** `dist_ma20 = Close_t / MA20_t - 1`. Close=1.050, MA20=1.000 → +5%. Nó giúp biểu diễn giá đang cao/thấp bao nhiêu so với nền giá, thay vì đưa chênh lệch điểm khó so giữa các thời kỳ.

**Chênh hai MA:** `ma50_200 = MA50/MA200 - 1`. MA50=1.060, MA200=1.000 → +6%. Đây là quan hệ giữa hai đường trung bình, khác với giá hiện tại cách MA200.

**Độ dốc `slope_ma20`:** code dùng `MA20_t / MA20_(t-5) - 1`. MA20 tăng từ 1.000 lên 1.010 trong năm phiên → +1%. Không phải đạo hàm toán học liên tục.

**Drawdown — mức giảm từ đỉnh cửa sổ:** `drawdown60 = Close_t / max(Close trong 60 phiên) - 1`. Đỉnh đóng cửa 1.200, hiện tại 1.080 → -10%. Đo khoảng cách tới đỉnh quá khứ, không đo mức sẽ giảm tiếp.

**Khối lượng tương đối:** `relative_volume20 = Volume_t / mean(Volume trong 20 phiên)`. Hôm nay 150 triệu, trung bình 100 triệu → 1,5 lần. Cả tử và mẫu phải cùng đơn vị; con số này giúp so độ sôi động với nền gần đây.

### 7.3. RSI, MACD và các chỉ báo khác trước đây chỉ được nêu tên

**RSI14:** chỉ báo từ 0 đến 100, so mức tăng trung bình với mức giảm trung bình trong 14 thay đổi giá gần nhất. Code hiện tại dùng trung bình trượt đơn giản cho tăng/giảm, không mặc định giống mọi biến thể RSI Wilder ở phần mềm khác.

Đặt G là trung bình các phần tăng (phiên giảm tính 0), L là trung bình độ lớn các phần giảm (phiên tăng tính 0). Khi L>0:

$$RS=G/L, \qquad RSI=100-100/(1+RS)$$

Ví dụ G=6 điểm, L=4 điểm → RS=1,5 → RSI=60. Nó mô tả sức tăng so với giảm gần đây. RSI cao không bảo đảm sắp giảm, RSI thấp không bảo đảm sắp tăng. Code xử lý riêng L=0 và trường hợp cả hai bằng 0.

**EMA — trung bình động ưu tiên giá trị gần:** khác MA lấy trọng số đều, EMA cho giá trị mới ảnh hưởng nhiều hơn. Công thức và ví dụ nằm ở mục 10 vì hệ thống còn dùng EMA trên điểm dự báo.

**MACD:** lấy EMA12 của giá trừ EMA26 của giá. Trong `macd_pct`, chênh lệch đó chia tiếp cho Close để bớt phụ thuộc mức điểm chỉ số. `macd_hist_pct` lấy MACD trừ EMA9 của chính MACD rồi chia Close. Mục đích là mô tả khác biệt giữa chuyển động nhanh và chậm; không phải dự đoán chắc chắn đảo chiều.

**Bollinger Bands:** dải quanh MA20, cận dưới MA20-2s_C và cận trên MA20+2s_C; s_C là độ lệch chuẩn của **điểm đóng cửa** 20 phiên, khác s của **lợi suất** ở mục 5. `bb_width=4s_C/MA20`; `bb_position=(Close-cận dưới)/(4s_C)`. MA20=1.000, s_C=10 → dải 980–1.020; Close=1.010 → vị trí 0,75. Giá ngoài dải có thể làm vị trí <0 hoặc >1.

**ATR14:** trung bình 14 giá trị True Range. True Range lấy lớn nhất của: High-Low; |High-Close phiên trước|; |Low-Close phiên trước|. `atr14_pct` chia ATR cho Close. Nó ghi nhận cả biên dao động trong phiên lẫn chênh so với phiên trước; không có dấu tăng/giảm.

**Nến giá:** cách biểu diễn Open, High, Low, Close. `range_pct=(High-Low)/Close`; `body_pct=(Close-Open)/Close`; `close_location=(Close-Low)/(High-Low)`. Ví dụ High=1.020, Low=980, Close=1.010 → close_location=0,75: đóng cửa nằm ở 75% khoảng từ đáy lên đỉnh phiên. Nếu High=Low, code phải xử lý chia 0.

**Vol20:** độ lệch chuẩn lợi suất log một phiên trong 20 phiên. Không nhầm với `Volume` là khối lượng và không nhầm với `horizon_sigma=vol20×√20`.

### 7.4. Độ rộng, vốn hóa và “xanh vỏ đỏ lòng”

**Độ rộng (breadth)** đo bao nhiêu cổ phiếu cùng tham gia chuyển động. `stocks_up_fraction`: số mã tăng chia số mã có lợi suất hợp lệ. Có 80 mã đủ dữ liệu, 20 mã tăng → 25%; không mặc định mẫu số luôn là 119.

`stocks_above_ma20` là trung bình các cờ 0/1 cho biết từng mã có giá trên MA20 của chính nó hay không, trên những mã đủ dữ liệu. Đây khác tỷ lệ mã tăng trong phiên.

**Vốn hóa:** về cơ bản là giá cổ phiếu nhân số cổ phiếu tương ứng theo định nghĩa nguồn. Mã vốn hóa lớn có thể ảnh hưởng chỉ số mạnh hơn mã nhỏ.

**Trọng số đều:** mỗi mã đủ dữ liệu có ảnh hưởng ngang nhau. **Trọng số vốn hóa:** ảnh hưởng theo tỷ trọng vốn hóa. Code dùng vốn hóa trễ một phiên để xác định trọng số trước kỳ lợi suất đang đo; không lấy cơ cấu cuối kỳ để mô tả lợi suất cả kỳ.

Ví dụ ba mã có lợi suất +2%, -1%, -1%; trọng số vốn hóa lần lượt 80%, 10%, 10%:

- Trung bình đều: (2-1-1)/3 = 0%.
- Trung bình theo vốn hóa: 0,8×2%+0,1×(-1%)+0,1×(-1%) = 1,4%.
- `cap_minus_equal_return1` = 1,4 điểm phần trăm.

Điểm số dương lớn có thể phản ánh nhóm vốn hóa lớn dẫn dắt dù nhiều mã yếu. **Không đủ bằng chứng kết luận có người “kéo trụ xả hàng”.** Đây là tính trên tập con có dữ liệu, không phải phép tái dựng hoàn hảo toàn bộ VN-Index.

### 7.5. Các thuật ngữ của D3

| Thuật ngữ | Hiểu bằng lời | Cách xây dựng/đầu vào | Vì sao đưa vào |
|---|---|---|---|
| Shock | Phiên biến động mạnh so với nền trước đó | `shock_now = r_t / s_(t-1)` | Phân biệt mức giảm thường gặp với cú sốc |
| Lag | Giá trị trễ | `shock_lag1` lấy shock phiên trước | Mô tả diễn biến nối tiếp |
| Downside energy share | Tỷ trọng bình phương lợi suất thuộc phía âm | Cộng r² của phiên giảm / tổng r² trong cửa sổ | Mức dao động tập trung vào phía giảm đến đâu |
| Dispersion | Độ phân tán lợi suất giữa các mã cùng ngày | Ví dụ độ lệch chuẩn của lợi suất các mã | Phân hóa mạnh hay cùng chuyển động |
| IQR | Khoảng tứ phân vị, Q75-Q25 | Giá trị tại phân vị 75% trừ 25% | Đo phân tán ít nhạy với cực trị hơn |
| Skew | Độ bất đối xứng của phân phối lợi suất | Tính trên cửa sổ lợi suất | Mô tả hai phía tăng/giảm khác nhau |
| Kurtosis | Thước đo liên quan độ nặng đuôi so với chuẩn theo quy ước hàm tính | Tính trên cửa sổ lợi suất | Nhận diện sự xuất hiện giá trị cực đoan |
| McClellan Oscillator | Chênh lệch đường nhanh/chậm của độ rộng | EMA19 trừ EMA39 của chênh lệch mã tăng/giảm | Độ rộng đang mạnh lên hay yếu đi |
| Arms TRIN | So tỷ lệ số mã tăng/giảm với tỷ lệ khối lượng của chúng | (số mã tăng/số mã giảm)/(khối lượng mã tăng/khối lượng mã giảm), có xử lý mẫu số | Bổ sung quan hệ giữa độ rộng và khối lượng |
| Amihud | Giá đổi nhiều trên một đơn vị giao dịch | Code dùng trung bình `abs(r)/(Close×Volume)` | Proxy mức kém thanh khoản |
| Sector relative strength | Sức mạnh ngành tương đối | Lợi suất nhóm ngành trừ thị trường theo cách code tổng hợp | Mô tả nhóm ngành dẫn dắt |
| Ceiling/floor | Giá trần/sàn của phiên theo nguồn | Tỷ lệ mã chạm mức này | Mô tả áp lực giao dịch cực đoan |
| Put-through | Giao dịch thỏa thuận | Tỷ trọng giá trị thỏa thuận trong tổng theo công thức code | Phân biệt cấu trúc giao dịch |

`Proxy` nghĩa là đại lượng đại diện gần đúng. Với Amihud tính trực tiếp trên chỉ số, `Close×Volume` không phải giá trị giao dịch tiền tệ chính xác; phải mô tả là proxy, không diễn giải đơn vị như thanh khoản tiền tệ của một cổ phiếu.

### 7.6. Vĩ mô, định giá và D6

- **VIX:** chỉ số biến động kỳ vọng từ thị trường quyền chọn S&P 500, không phải phần trăm thị trường chắc chắn sẽ giảm.
- **US10Y/US3M:** lợi suất trái phiếu Mỹ kỳ hạn 10 năm/3 tháng. Trong điều kiện R3, `4,15` nghĩa là 4,15%/năm theo thang dữ liệu, không nhập 0,0415 thay vào cùng điều kiện.
- **USD/VND:** số VND đổi một USD. Tăng nghĩa là USD đắt lên so với VND.
- **DXY:** chỉ số sức mạnh USD so với một rổ tiền tệ; **EEM:** quỹ ETF thị trường mới nổi.
- **P/E:** giá chia lợi nhuận trên mỗi cổ phiếu; ở cấp chỉ số dùng định nghĩa tổng hợp của nguồn. P/E=15 không phải thị trường chắc chắn rẻ hay đắt.
- **P/B:** giá so với giá trị sổ sách; **P/S:** giá so với doanh thu; **Dividend Yield:** tỷ suất cổ tức theo nguồn.
- **Yield curve spread:** US10Y-US3M. Ví dụ 4,2%-4,8%=-0,6 **điểm phần trăm**.
- **Equity risk premium proxy:** `100/P_E - US10Y`. P/E=15 → earnings yield≈6,67%; US10Y=4,2% → proxy≈2,47 điểm phần trăm. Đây chỉ là đại diện chênh lệch định giá, không phải ước lượng đầy đủ phần bù rủi ro cổ phiếu Việt Nam vì khác thị trường, tiền tệ và mức rủi ro.
- **Correlation/tương quan:** mức cùng biến thiên trong cửa sổ, thường từ -1 đến +1; không chứng minh nguyên nhân.
- **Velocity:** mức thay đổi chỉ báo. `vel5_x = x_t - x_(t-5)`. Tỷ lệ trên MA20 từ 0,40 lên 0,55 → +0,15, tức +15 điểm phần trăm.
- **Interaction/tương tác:** kết hợp hai đặc trưng bằng phép nhân. Ví dụ `(breadth-0,5)×momentum_z20` để thể hiện động lượng trong bối cảnh độ rộng; không bảo đảm nhân lên sẽ hữu ích.

**Vì sao không chỉ dùng toàn bộ cột?** Dự án có model dùng D4 nhiều cột. Nhưng thêm cột có thể thêm nhiễu, trùng thông tin và ô thiếu. So D0–D6 giúp đánh giá đóng góp nhóm dữ liệu; kết hợp các bộ là lựa chọn thực nghiệm, không phải vì LightGBM không đọc nổi toàn bộ cột.

## 8. Train thực sự làm gì? Một cây và nhiều cây khác nhau thế nào?

### 8.1. Cây quyết định

Một cây đặt những câu hỏi chia dữ liệu thành nhóm, ví dụ “tỷ lệ mã trên MA20 có lớn hơn 0,5 không?”. Sau nhiều lần chia, mẫu rơi vào một **lá**; lá đưa ra điểm/giá trị dự đoán.

```text
Tỷ lệ mã trên MA20 > 50%?
├─ Có: xem thêm xu hướng gần đây → tới một lá
└─ Không: xem thêm biến động → tới một lá khác
```

Đây chỉ là minh họa. Ngưỡng chia trong model thật được học từ Train, không khẳng định cây thật chứa đúng các câu hỏi trên.

**Cây quá sâu:** chia quá nhiều lần, các lá còn rất ít mẫu. Model có thể nhớ những tình huống riêng trong lịch sử nhưng đoán kém ở ngày mới. Đó là **overfitting/quá khớp**. Ngược lại, model quá đơn giản có thể bỏ lỡ quan hệ quan trọng, gọi là **underfitting/chưa khớp đủ**.

### 8.2. LightGBM và XGBoost

Đây là hai thư viện/thuật toán thuộc nhóm **gradient boosting cây quyết định**. Một model của chúng đã có nhiều cây, học lần lượt để cải thiện mục tiêu huấn luyện. Một model LightGBM không đồng nghĩa một cây đơn lẻ.

- **Classifier/phân loại:** học y để đưa điểm ba lớp.
- **Regressor/hồi quy:** học một con số, ở đây là z.
- **Random Forest:** kết hợp các cây học trên các mẫu/cột ngẫu nhiên rồi gộp; được dùng trong thử nghiệm baseline, không phải nhánh của tổ hợp 5 năm cuối ở mục 9.

### 8.3. Các cấu hình trong code

| Tên | Nghĩa | Ví dụ và tác dụng |
|---|---|---|
| `n_estimators` | Số vòng boosting | 100 vòng; đa lớp có thể có nhiều cây trên mỗi vòng, không tự gọi là đúng 100 cây vật lý |
| `num_leaves` | Giới hạn số lá mỗi cây | 15: giới hạn độ phức tạp |
| `max_depth` | Giới hạn số tầng chia | 3 hoặc 4 ở một số nhánh; không phải model chỉ học 3–4 đặc trưng |
| `learning_rate` | Mức đóng góp mỗi bước học | 0,02: bước nhỏ, không phải tỷ lệ đoán đúng |
| `min_child_samples` | Yêu cầu số mẫu tối thiểu ở lá theo cấu hình LightGBM | 80 hoặc 100 ở một số nhánh để tránh lá quá ít mẫu |
| `reg_lambda` | Mức phạt L2 để hạn chế giá trị model quá cực đoan | 20 ở nhiều cấu hình; khác trọng số tổ hợp |
| `colsample_bytree` | Tỷ lệ cột lấy cho cây | 0,8: cho phép dùng một phần cột mỗi cây |
| `subsample` | Cấu hình tỷ lệ lấy mẫu hàng | Hiệu lực phụ thuộc thư viện và cấu hình kèm theo; không chỉ đọc một giá trị rồi kết luận đã bật bagging |
| `random_state`/seed | Điều khiển ngẫu nhiên để tái lập | 17, 42, 2026; không phải năm dữ liệu khi nằm trong danh sách seed |
| `class_weight` | Trọng số lỗi theo lớp | `balanced`: tăng ảnh hưởng tương đối của lớp hiếm |
| `sample_weight` | Trọng số từng mẫu | Có thể kết hợp trọng số lớp và độ gần thời gian |

**Mục tiêu học/loss:** thước đo lỗi thuật toán cố giảm trên Train. Phân loại thường phạt mạnh khi dự đoán sai mà quá tự tin; hồi quy phạt chênh lệch giữa số dự đoán và số thật theo loss đã chọn. Macro-F1 là thước đo đánh giá; không phải cứ `.fit()` là cây trực tiếp tối ưu Macro-F1.

<a id="kien-truc"></a>

## 9. Tổ hợp Ultra-Ensemble v3: nhánh nào nhận gì, học gì, vì sao nằm đó?

### 9.1. Xem toàn bộ luồng trước

![Sơ đồ giải thích kiến trúc benchmark Ultra-Ensemble v3](reports/model_explanation/ultra_v3_architecture_20261109.png)

Ảnh minh họa tổng quan. Ô tạo đáp án dùng **Close_t và Close_(t+20)** cùng σ quá khứ, không thể tạo đáp án tương lai chỉ từ X hôm nay. Bảng và code bên dưới là nguồn đối chiếu chi tiết.

```mermaid
flowchart TD
    A[Thông tin đã có đến phiên t] --> B[Tính bảng đặc trưng X]
    H[Giá sau 20 phiên - chỉ biết khi nhìn lại lịch sử] --> Y[Tạo y và z]
    A --> Y
    B --> S[Chia thời gian - chọn mẫu có nhãn trưởng thành]
    Y --> S
    S --> P[Fit tiền xử lý trên Train]
    P --> C[Phân loại D1 D2 D3 D4 D5 - học y]
    P --> R[LightGBM D2 ưu tiên mẫu gần - học y]
    P --> Z[LightGBM D6 hồi quy - học z]
    S --> K[KNN - lưu mẫu và thống kê chuẩn hóa]
    C --> W[Đổi về điểm ba lớp - trộn theo trọng số]
    R --> W
    Z --> W
    K --> W
    W --> E[EMA-12 và trộn điểm thô]
    E --> G[Quy tắc R1 R2 R3]
    G --> T[Ưu tiên lớp - chuẩn hóa - chọn điểm cao nhất]
    T --> O[Bear hoặc Sideway hoặc Bull]
```

Các model độc lập ở bước học; “song song” nói về quan hệ kiến trúc, không bảo đảm code chạy đồng thời trên nhiều CPU.

### 9.2. Tổ hợp có trọng số là gì?

Một nhánh đưa ba điểm theo thứ tự `[Bear, Sideway, Bull]`. Các nhánh dùng cùng thứ tự để cộng đúng lớp.

| Model minh họa | Bear | Sideway | Bull | Trọng số tổ hợp |
|---|---:|---:|---:|---:|
| A | 0,10 | 0,30 | 0,60 | 0,70 |
| B | 0,20 | 0,40 | 0,40 | 0,30 |

$$P_c=\sum_m w_m p_{m,c}$$

- m: chỉ số model, như A hoặc B.
- c: lớp đang tính, như Bull.
- w_m: trọng số ảnh hưởng của model m, không phải cột X.
- p_m,c: điểm model m dành cho lớp c.
- P_c: điểm chung của lớp c.

Bull = 0,7×0,6+0,3×0,4=0,54; Bear=0,13; Sideway=0,33. Chọn Bull nếu đây là điểm cuối vì 0,54 cao nhất. Trọng số lớn hơn nghĩa là ảnh hưởng lớn hơn, không có nghĩa model đó luôn đúng hơn ở từng ngày.

Tên phù hợp là **weighted blending/soft voting**, tức trộn điểm theo trọng số. Code/report có chỗ dùng “stacking”, nhưng phép tổ hợp cuối này không có một meta-model được train riêng để học cách kết hợp.

### 9.3. Các nhánh được chọn trong benchmark 2022–2026

Đối chiếu `w_champ` và `full_evaluation_report.json`:

| Nhánh | X đưa vào | Đáp án/thông tin lịch sử | Trọng số | Ý đồ thiết kế |
|---|---|---|---:|---|
| LightGBM D2, trung bình 3 seed | D2 | y | 23,17% | Góc nhìn nội tại thị trường và độ rộng |
| LightGBM D5 | D5_curated | y | 19,23% | Bộ nhiều nguồn đã chọn lọc |
| LightGBM D4 | D4_omnibus | y | 15,45% | Giữ góc nhìn từ bộ thông tin rộng |
| LightGBM D2 ưu tiên mẫu gần | D2 | y, trọng số từng mẫu | 11,58% | Tăng ảnh hưởng dữ liệu gần hiện tại |
| XGBoost D4 | D4_omnibus | y | 11,16% | Thuật toán/cấu hình cây khác để bổ sung dự báo |
| LightGBM D3 | D3_shock_cross | y | 7,72% | Góc nhìn cú sốc và cấu trúc giao dịch |
| LightGBM D1, trung bình 3 seed | D1 | y | 7,72% | Bộ đơn giản hơn, ít phụ thuộc nguồn bổ sung |
| LightGBM hồi quy D6 | D6_ultra | z | 2,01% | Giữ biên độ rồi chuyển về điểm ba lớp |
| Analog Macro KNN | Bộ 17 cột riêng trong `ANALOG_MACRO_COLS` | Lợi suất tương lai và σ của mẫu đã trưởng thành | 1,96% | Đối chiếu các trường hợp lịch sử tương đồng |

Trọng số cộng thành 100%. Hai nhóm 3 seed chia trọng số nhóm cho ba model rồi lấy trung bình. Đây là chín luồng được chọn, không phải toàn bộ model từng thử nghiệm. Không nói “101 model đều chạy trong bản cuối” chỉ vì nhiều luồng ứng viên đã được khảo sát.

**Tại sao không chỉ một model?** Có thể chỉ một model, và dự án có baseline như vậy. Tổ hợp nhằm tận dụng lỗi khác nhau; tất cả cùng sai thì trộn không tự sửa được. Trọng số chính xác phải được lựa chọn/kiểm chứng qua giao thức đánh giá, không suy ra từ định luật tài chính.

### 9.4. Ưu tiên dữ liệu gần dùng trọng số ra sao?

$$w_{time}=2^{-a/1250}$$

- a: tuổi mẫu tính bằng số phiên so với mẫu Train gần nhất.
- 1250: chu kỳ bán rã, xấp xỉ 5 năm nếu khoảng 250 phiên/năm.
- w_time: trọng số thời gian của **một mẫu**, khác trọng số **một model**.

Tuổi 0 → 1; tuổi 1250 → 0,5; tuổi 2500 → 0,25. Dữ liệu cũ vẫn có ảnh hưởng, chỉ giảm tương đối. Code kết hợp thêm trọng số lớp. Đây là giả thuyết cấu trúc gần đây quan trọng hơn, không phải quá khứ xa vô dụng.

### 9.5. Hồi quy đổi một con số thành ba điểm thế nào?

Model dự đoán z_hat. Gần +2 thì nghiêng Bull, gần -2 nghiêng Bear, gần 0 nghiêng Sideway. Code không chỉ cắt z_hat thành nhãn mà đặt một phân phối bất định quanh dự đoán.

Trong benchmark, hàm dù tên `gaussian_z_to_probs` dùng **Student-t**, với bậc tự do df=6. Đây là phân phối có đuôi dày hơn chuẩn, dùng làm giả định phân bổ điểm vào ba vùng.

**CDF:** hàm trả phần khối lượng phân phối nằm bên trái một mốc. Gọi F là CDF Student-t và s là hệ số độ rộng (scale, ở nhánh theo năm dùng 0,85):

$$p_{Bear}=F((-1-\hat z)/s),\qquad p_{Bull}=1-F((1-\hat z)/s)$$

$$p_{Sideway}=1-p_{Bear}-p_{Bull}$$

- -1 và +1: ranh giới nhãn theo đơn vị z vì z=R/σ.
- z_hat: số vừa dự báo, không phải z thật của ngày mới.
- s: mức phân tán giả định; lớn hơn thường làm điểm bớt tập trung.
- F: được thư viện tính, không phải feature phải thu thập.

Sau đó code chia điểm từng lớp cho tỷ lệ lớp đó trong Train rồi chuẩn hóa. Nên gọi kết quả là **điểm lớp**, không mặc định xác suất đã hiệu chuẩn. Student-t, df, scale và cách hiệu chỉnh là cấu hình, không chứng minh lợi suất thật tuân theo phân phối này.

### 9.6. KNN tìm những ngày giống nhau bằng cách nào?

KNN là K hàng xóm gần nhất. “Gần” là gần trong không gian đặc trưng, không phải gần ngày trên lịch.

1. Chọn bộ cột xu hướng, biến động, độ rộng, ngành, VIX, tỷ giá…
2. Điền thiếu bằng trung vị Train; chuẩn hóa bằng trung vị và IQR Train.
3. Tính khoảng cách ngày mới đến từng mẫu Train: chênh từng cột, bình phương, cộng rồi căn — khoảng cách Euclid.
4. Lấy 110 mẫu có khoảng cách nhỏ nhất; mẫu giống hơn có trọng số lớn hơn theo hàm giảm dạng Gauss.
5. Dùng lợi suất tương lai **đã biết** của các mẫu đó để xây điểm ba lớp. Code phối hợp góc nhìn lợi suất gốc và lợi suất chia σ, rồi điều chỉnh theo tần suất lớp.

Vì sao chuẩn hóa? Nếu không, cột RSI khoảng 0–100 có thể lấn át lợi suất khoảng 0,01 chỉ vì khác thang đo. Tìm tương đồng không chứng minh tương lai sẽ lặp lại.

## 10. Sau khi trộn, vì sao còn EMA và R1–R3?

### 10.1. EMA làm mượt điểm dự báo

Điểm có thể nhảy mạnh giữa các ngày do nhiễu. EMA kết hợp điểm mới với trạng thái cũ:

$$E_t=\alpha P_t+(1-\alpha)E_{t-1},\qquad \alpha=2/(span+1)$$

- P_t: vector điểm ba lớp sau khi trộn hôm nay.
- E_(t-1): vector EMA đã lưu từ phiên trước.
- E_t: EMA mới.
- span=12 → alpha=2/13≈0,15385. EMA-12 không phải chỉ nhớ đúng 12 ngày rồi xóa phần xa hơn.

Ví dụ riêng Bull: P_t=0,70; E_(t-1)=0,40 → E_t≈0,15385×0,70+0,84615×0,40≈0,44615.

Cấu hình benchmark trộn tiếp:

$$S_t=0,08P_t+0,92E_t$$

Bull trong ví dụ thành 0,08×0,70+0,92×0,44615≈0,46646.

**Vì sao đặt sau tổ hợp?** Làm mượt điểm chung trước khi quyết định. Chỉ dùng hiện tại và quá khứ, không dùng nhãn tương lai. Hai nhãn kề nhau có kỳ tương lai chồng lấn 19 phiên, tạo động cơ thử làm mượt; nhưng nhãn vẫn có thể đổi nhanh gần ranh giới. Đánh đổi của EMA là phản ứng chậm khi đảo chiều.

### 10.2. R1–R3 là quy tắc do người xây hệ thống đặt

Đây là **điều kiện nếu–thì hiệu chỉnh điểm**, không phải model cây train riêng hay quy luật kinh tế luôn đúng. “Dùng thông tin ngày t” nói về thời điểm dữ liệu, không chứng minh quan hệ nhân quả kinh tế.

Nhắc lại: `ma50_200=MA50/MA200-1`; `dist_maN=Close/MAN-1`; `drawdown60` là mức giảm từ đỉnh đóng cửa 60 phiên.

| Quy tắc | Điều kiện cùng thỏa theo code | Hiệu chỉnh trước chuẩn hóa | Giả thuyết |
|---|---|---|---|
| R1 | ma50_200>0,054; drawdown60<-0,114; -0,04<dist_ma200<0,015 | Bull cộng 0,38; Sideway nhân 0,45 | Giảm sâu về vùng MA dài hạn trong cấu trúc tăng có thể hồi phục |
| R2 | ma50_200>0,02; -0,055<drawdown60<-0,022; RSI14<40; tỷ lệ trên MA20<0,35 | Sideway cộng 0,25; Bear nhân 0,65 | Giảm nhẹ nhưng tín hiệu ngắn hạn yếu có thể ổn định lại |
| R3 | drawdown60>-0,011; dist_ma50>0,042; US10Y>4,15; P/E>14,78; USD/VND ret20>0,0055 | Bear cộng 0,32; Sideway nhân 0,55 | Giá cao cùng áp lực định giá/tỷ giá/lãi suất có thể rủi ro điều chỉnh |

Đọc R3: giá cách đỉnh 60 phiên dưới 1,1%, cao hơn MA50 trên 4,2%, US10Y trên 4,15%, P/E trên 14,78 và lợi suất log USD/VND 20 kỳ trên 0,0055. Số cuối xấp xỉ tăng đơn 0,55%, không hoàn toàn bằng.

Ví dụ R1 tác động vào `[0,2; 0,5; 0,3]` theo thứ tự Bear, Sideway, Bull:

- Sau cộng/nhân: `[0,2; 0,225; 0,68]`, tổng 1,105.
- Chia từng số cho 1,105: khoảng `[0,181; 0,204; 0,615]`.

Đó là **chuẩn hóa tổng bằng 1**. Không cộng 0,38 rồi đọc như xác suất cuối.

Ngưỡng 14,78 hay mức cộng 0,32 là cấu hình cần giải thích cách chọn. Không nói khi điều kiện xuất hiện thì tổ chức luôn bắt đáy hoặc cơ quan điều hành chắc chắn hút tiền.

### 10.3. Ưu tiên lớp và chọn nhãn cuối

Code nhân điểm lần lượt với `[1,18; 0,94; 1,00]` cho `[Bear, Sideway, Bull]`, rồi chuẩn hóa. Đây là **class tilt**: tăng ảnh hưởng tương đối Bear, giảm Sideway so với Bull, không phải ngưỡng “chọn Bear khi điểm vượt 1,18”.

Cuối cùng `argmax` chọn lớp có điểm cao nhất. Tổng bằng 1 chưa đủ để nói “Bull 60% nghĩa là trong 100 lần như vậy tăng đúng 60 lần”; muốn nói vậy cần kiểm tra **calibration/hiệu chuẩn xác suất**.

## 11. Chia Train/Test, xử lý thiếu và chống rò rỉ tương lai

### 11.1. Ba vai trò dữ liệu

| Tên | Dùng để làm gì? |
|---|---|
| Train | Học tham số model và thống kê tiền xử lý |
| Validation/Development | Chọn cấu hình, trọng số, ngưỡng |
| Test/Holdout | Đánh giá cấu hình đã chốt trên giai đoạn chưa tham gia lựa chọn |

Nếu xem kết quả một giai đoạn rồi sửa model để nâng điểm tại đó, giai đoạn ấy đã tham gia phát triển. Chia theo thời gian là cần thiết nhưng **không tự biến điểm sau nhiều lần chọn cấu hình thành đánh giá độc lập**.

### 11.2. Nhãn trưởng thành và khoảng cách ly

Giả sử đánh số phiên 1, 2,… và cần dự báo từ phiên 101:

- Mẫu phiên 75 cần giá phiên 95: đã biết trước 101, có thể train nếu điều kiện khác hợp lệ.
- Mẫu phiên 90 cần giá phiên 110: chưa biết, không được train tại mốc 101.
- Mẫu phiên 81 kết thúc nhãn ở 101: code benchmark dùng dấu `<`, nên cũng loại.

Điều kiện trong `mature_train_ids`:

```text
Ngày mẫu < mốc bắt đầu đánh giá
VÀ ngày kết thúc nhãn < mốc bắt đầu đánh giá
VÀ nhãn hợp lệ, đủ điều kiện khởi động chỉ báo
```

Đây là **purging/loại mẫu có nhãn chạm tương lai của kỳ đánh giá**. Cửa sổ 20 phiên tạo vùng loại gần biên, nhưng không nên nói mọi khoảng cách thực tế luôn đúng một con số bất kể thiếu dữ liệu và điều kiện khởi động.

Bản train cuối để triển khai dùng `label_end_date <= ngày dữ liệu cuối`, phù hợp với giả định đã quan sát xong phiên cuối đó. Khác biệt `<` và `<=` phải gắn với thời điểm biết dữ liệu cụ thể.

### 11.3. Dữ liệu thiếu và tiền xử lý

**NaN/missing:** ô chưa có giá trị, khác số 0. VN30 chưa có ở giai đoạn đầu không có nghĩa lợi suất của nó bằng 0.

**Imputer:** điền thiếu. Ví dụ Train có [10, 12, thiếu, 100], trung vị phần có dữ liệu là 12; ô thiếu được điền 12. Nếu một cột Train hoàn toàn thiếu, cần quy tắc dự phòng theo implementation.

**Missing indicator:** thêm cờ 1 nếu ô gốc thiếu, 0 nếu có dữ liệu. Máy có thể phân biệt giá trị thật với giá trị vừa điền, nhưng cờ không giải thích được lý do thiếu.

**StandardScaler/chuẩn hóa:**

$$x'=(x-\mu_{Train})/s_{Train}$$

- x: một giá trị đầu vào.
- μ_Train: trung bình cột trên Train sau xử lý phù hợp.
- s_Train: độ lệch chuẩn cột trên Train.
- x': giá trị sau đổi thang, không phải nhãn z ở mục 5.

Ví dụ μ=50, s=10, x=70 → x'=2. Code có xử lý cột s=0 và chặn cực trị. **Fit** là tính/học các thống kê này; **transform** là áp dụng thống kê đã học vào dữ liệu khác. Không fit lại bằng cả Test. Cây thường không bắt buộc chuẩn hóa, nhưng pipeline đang áp dụng; chuẩn hóa đặc biệt có ý nghĩa với khoảng cách KNN.

267 là số cột thô đầu vào chung, không bao gồm mọi cột cờ thiếu được nối thêm bên trong từng nhánh.

### 11.4. Thời điểm có dữ liệu quốc tế và tin tức

- Code xây đặc trưng quốc tế hiện tại dùng ngày khả dụng = ngày nguồn +2 **ngày lịch**, rồi nối lùi lấy bản ghi gần nhất không vượt ngày dự báo. Đây là độ trễ bảo thủ, không phải +2 phiên Việt Nam.
- Tin có giờ từ 15:00 trở đi được chuyển ngày hiệu lực sang ngày lịch tiếp theo trong bước chấm điểm. Cách nối tiếp vào lịch giao dịch cũng phải được xem cùng quy tắc này; ngày mai có thể là ngày nghỉ.
- Dữ liệu định giá hiện nối lùi theo ngày báo cáo; để khẳng định point-in-time đầy đủ cần kiểm chứng ngày công bố thực và việc sửa dữ liệu của nguồn.
- Bản ghi không có giờ hoặc giờ không phân tích được là một giới hạn; quy tắc giờ không tự bảo đảm mọi tin đều được xử lý đúng.

**Data leakage/rò rỉ dữ liệu:** model hoặc quy trình lựa chọn được lợi từ thông tin không được phép biết tại thời điểm giả lập. Các chốt trên giảm những dạng rò rỉ cụ thể, không thay thế kiểm toán toàn bộ nguồn và quá trình chọn cấu hình.

### 11.5. Walk-forward: học quá khứ rồi đánh giá giai đoạn sau

```text
Lần 1: Train các mẫu đã có đáp án trước 2022 → dự báo giai đoạn 2022
Lần 2: mở rộng lịch sử đủ điều kiện trước 2023 → dự báo 2023
Lần 3: tiếp tục cho các mốc sau
```

**Fold:** một lượt chia train/đánh giá. **Expanding window:** cửa sổ Train mở rộng dần. **Refit:** train lại tại một mốc cập nhật. Một số luồng dự án cập nhật theo năm, một số theo khối phiên; không suy rằng mọi nhánh có cùng lịch refit.

Benchmark 5 năm có 1.179 mẫu đánh giá: 249 năm 2022, 249 năm 2023, 250 năm 2024, 249 năm 2025 và 182 năm 2026. Năm 2026 là phần dữ liệu đánh giá đã có nhãn, không phải toàn bộ năm dương lịch. Không lấy số dòng thô trước một năm làm ngay số mẫu Train vì còn loại nhãn chưa trưởng thành và điều kiện khởi động.

<a id="doc-ket-qua"></a>

## 12. Đọc kết quả: Accuracy, Precision, Recall, Macro-F1

### 12.1. Accuracy là tỷ lệ đoán đúng

$$Accuracy=\text{số mẫu đoán đúng}/\text{tổng số mẫu}$$

Ví dụ đúng 70/100 → 70%. Nếu Sideway chiếm đa số, chỉ đoán Sideway vẫn có thể đạt Accuracy khá cao mà bỏ hết Bear/Bull. Đó là lý do dự án dùng thêm Macro-F1.

### 12.2. Precision và Recall trả lời hai câu khác nhau

Xét riêng Bear. Giả sử thực tế có 20 mẫu Bear; máy dự đoán Bear ở 10 mẫu, trong đó 8 đúng:

- **TP (true positive):** 8 mẫu thật sự Bear và máy cũng đoán Bear.
- **FP (false positive):** 2 mẫu máy đoán Bear nhưng thực tế không Bear — báo nhầm.
- **FN (false negative):** 12 mẫu thực tế Bear mà máy đoán lớp khác — bỏ sót.

$$Precision=TP/(TP+FP)=8/10=80\%$$

Đọc: trong các lần máy báo Bear, bao nhiêu lần đúng?

$$Recall=TP/(TP+FN)=8/20=40\%$$

Đọc: trong tất cả mẫu Bear thật, máy tìm được bao nhiêu?

### 12.3. F1 gộp hai mặt, Macro-F1 cho các lớp trọng số ngang nhau

$$F1=2\times Precision\times Recall/(Precision+Recall)$$

Thay 0,8 và 0,4 vào → F1≈0,5333, tức 53,33%. Đây là trung bình điều hòa; khi một trong hai mặt thấp, F1 bị kéo xuống. Khi không có mẫu dự đoán hay mẫu thật của một lớp, kết quả phụ thuộc quy ước xử lý; code liên quan dùng các lớp cố định và `zero_division=0`.

Tính F1 riêng cho Bear, Sideway, Bull rồi:

$$MacroF1=(F1_{Bear}+F1_{Sideway}+F1_{Bull})/3$$

Ví dụ ba F1 là 0,50; 0,80; 0,60 → Macro-F1≈0,6333. Mỗi lớp ảnh hưởng bằng nhau dù số mẫu khác nhau. **Macro-F1 cao không bảo đảm ba lớp giỏi bằng nhau**; vẫn phải xem từng lớp.

### 12.4. Mean 5Y và Pooled khác nhau

- **Mean 5Y Macro-F1:** tính Macro-F1 từng năm rồi lấy trung bình năm giá trị.
- **Pooled Macro-F1:** gộp toàn bộ mẫu đánh giá các năm, đếm lỗi chung rồi tính Macro-F1 một lần.
- **Worst-year:** điểm năm thấp nhất.
- **Confusion matrix/ma trận nhầm lẫn:** bảng đếm nhãn thật theo hàng và nhãn dự đoán theo cột, theo quy ước trong báo cáo.
- **Balanced Accuracy:** trung bình Recall theo lớp.
- **MCC:** hệ số đánh giá mức phù hợp giữa nhãn thật và dự đoán có xét cấu trúc nhầm lẫn; thường từ -1 đến +1, +1 là khớp hoàn toàn. Phải phân biệt MCC trung bình từng năm và MCC tính gộp.

### 12.5. Số liệu benchmark 5 năm đã lưu

Nguồn: `reports/vnindex_super_ensemble_20261107/full_evaluation_report.json`. Đây là kết quả lưu, không phải tài liệu này đã train lại để tái lập toàn bộ.

| Cấu hình | Mean 5Y Macro-F1 | Pooled Macro-F1 |
|---|---:|---:|
| Ultra-Ensemble v3 có gate và EMA | 60,33% | 64,68% |
| Ultra-Ensemble v2 có EMA, chưa gate | 56,15% | 62,72% |
| SuperEnsemble v1 | 54,96% | 61,46% |
| v3 có gate, không EMA | 54,81% | 57,69% |
| Một LightGBM D4 kèm EMA | 46,88% | 50,77% |
| Baseline D2 LightGBM | 46,13% | 50,77% |
| Baseline D1 XGBoost | 40,54% | 47,35% |
| Baseline D0 Random Forest | 39,78% | 44,51% |

| Năm | Macro-F1 của v3 |
|---|---:|
| 2022 | 63,18% |
| 2023 | 60,16% |
| 2024 | 53,19% |
| 2025 | 62,78% |
| 2026, phần đánh giá có nhãn | 62,33% |

60,33% **không phải tỷ lệ đoán đúng**. Báo cáo lưu Pooled Accuracy khoảng 70,91%, là thước đo khác. Pooled confusion matrix của v3 có số mẫu thật Bear=191, Sideway=752, Bull=236; tỷ lệ trên benchmark này không được gọi là tỷ lệ của toàn bộ lịch sử 20 năm.

Từ 46,13% lên 60,33% là tăng **14,20 điểm phần trăm**, không diễn đạt lẫn với mức tăng tương đối 14,20%.

## 13. Kiểm định thống kê và giới hạn của kết quả

### 13.1. Bootstrap là gì, vì sao lấy theo khối?

**Bootstrap:** lấy mẫu lại từ kết quả hiện có nhiều lần để xem thước đo dao động thế nào. **Paired:** giữ dự đoán hai model trên cùng các mẫu được chọn để so công bằng. **Moving-block:** lấy các đoạn ngày liên tiếp thay vì từng ngày rời rạc.

Lý do: nhãn T+20 hai ngày kề nhau chia sẻ nhiều phiên tương lai, nên các quan sát không độc lập hoàn toàn. Khối dài L=20 hoặc L=60 phiên giữ lại một phần cấu trúc phụ thuộc đó. L là cấu hình lấy mẫu, khác số cây hoặc kỳ hạn model dù có thể trùng số 20.

Báo cáo lưu 2.000 lần lấy mẫu lại. Chênh Mean 5Y Macro-F1 v3 so với baseline D2 khoảng +14,20 điểm phần trăm; khoảng tin cậy 95%:

| Độ dài khối | Khoảng chênh điểm phần trăm |
|---|---|
| 20 phiên | [+7,94; +20,57] |
| 60 phiên | [+8,97; +20,95] |

**Khoảng tin cậy** mô tả bất định theo thủ tục và dữ liệu đang xét. Khoảng nằm trên 0 hỗ trợ kết luận ưu thế trong phép so sánh đã thực hiện. Không suy riêng từ khoảng 95% rằng p chắc chắn <0,01, không suy thành xác suất thắng trong tương lai.

### 13.2. Development 4-fold không phải chấm lại nguyên xi cùng kiến trúc

Báo cáo có bộ development 1.560 mẫu: Mean 4-fold Macro-F1 59,59%, Pooled 60,20%, so với `shock_shrink` lần lượt 51,37% và 52,98%.

Code `evaluate_4fold_shock_benchmark` xây tổ hợp khác: LightGBM D2/D4/D5/D6, Ridge hồi quy, KNN, phối với các luồng cũ; đồng thời tìm cấu hình làm mượt/tilt trên điểm của chính các fold. **Ridge** là hồi quy tuyến tính có điều chuẩn, khác LightGBM hồi quy.

Không dùng con số này để nói kiến trúc chín luồng ở mục 9 đã được kiểm chứng trên holdout độc lập. Đây là kết quả development bổ sung với cấu hình/giao thức riêng.

### 13.3. Các giới hạn cần nói rõ

- Walk-forward hạn chế nhìn trước tại bước train, nhưng trọng số, gate và cấu hình có thể đã được chọn sau khi xem kết quả các giai đoạn đó. Cần giai đoạn chưa dùng chọn cấu hình để đánh giá cuối khách quan hơn.
- Bootstrap trên dự đoán đã chọn không tự loại thiên lệch do thử nhiều cấu hình rồi lấy cấu hình tốt nhất.
- Macro-F1 không chứng minh có lợi nhuận giao dịch sau phí, trượt giá và quy tắc vào/ra vị thế.
- Nguồn thiếu khác nhau, điều chỉnh giá, thời điểm công bố và dữ liệu sửa hồi tố còn cần kiểm chứng point-in-time.
- R1–R3 có động cơ giải thích kinh tế nhưng không chứng minh cơ chế nhân quả và không bảo đảm lặp lại.

## 14. Bản ONNX: đóng gói là gì và khác benchmark ở đâu?

### 14.1. ONNX không phải thuật toán mới

ONNX là định dạng biểu diễn phép tính của model để môi trường khác chạy. ONNX Runtime là chương trình thực hiện phép tính đó. Xuất file thành công không tự chứng minh điểm đánh giá giữ nguyên.

Thư mục: `artifacts/vnindex_ultra_v3_onnx_20261108_deploy/`.

Theo `contract.json`:

- Ngày dữ liệu cuối: 28/10/2026.
- Mẫu đủ nhãn train bản cuối: 5.108.
- Ngày mẫu Train cuối: 30/09/2026; ngày kết thúc nhãn cuối: 28/10/2026.
- Đầu vào chung: 267 đặc trưng thô theo thứ tự contract.
- Kích thước `model.onnx`: 4.313.622 byte, khoảng 4,11 MiB.

5.187 là số phiên thô, 5.108 là số mẫu đủ điều kiện train cuối; khác vì cần nhãn trưởng thành và điều kiện khởi động. Không coi hai số là mâu thuẫn.

### 14.2. Khác biệt cần giữ rõ

Script xuất hiện tại:

- Thay nhánh **XGBoost D4** của benchmark bằng **LightGBM D4 cấu hình khác**.
- Dùng xấp xỉ logistic khi chuyển z thành điểm, thay cho CDF Student-t chính xác của SciPy ở benchmark.
- Train lại các thành phần trên toàn bộ dữ liệu đủ nhãn đến ngày chốt, thay vì giữ nguyên model từng fold.

Logistic là hàm dạng `1/(1+exp(-k×x))` dùng xấp xỉ một bước tính; không có nghĩa thêm Logistic Regression được train riêng.

`verification.json` lưu PASS, 5.128 phiên chạy kiểm tra và thời gian một phiên trung vị khoảng 2,05 ms trên môi trường kiểm tra. **PASS chạy được không chứng minh dự báo tương đương benchmark.** Không tự gán 60,33% cho bản thay thế nếu chưa tái đánh giá hoặc kiểm tra parity phù hợp. Parity nghĩa là đối chiếu hai implementation xem đầu ra có tương đương trong sai số cho phép hay không. Điểm benchmark ghi trong contract vẫn là số tham chiếu.

### 14.3. Các đầu vào lúc chạy ONNX

| Tên | Nội dung | Vì sao cần? |
|---|---|---|
| `features` | Ma trận N dòng × 267 cột, đúng thứ tự contract | Mỗi nhánh lấy bộ cột riêng |
| `horizon_sigma` | Ngưỡng σ từ quá khứ của từng ngày | KNN có cách so lợi suất lịch sử với σ hiện tại |
| `previous_ema` | Ba giá trị EMA lưu từ phiên trước | Giữ trạng thái làm mượt |
| `contiguous` | Cờ nối tiếp trạng thái phiên trước hay không | Tránh áp trạng thái cũ vào phiên không liền mạch |

σ không phải nhãn tương lai vì tính từ lợi suất quá khứ. Cần code xây đặc trưng trước ONNX; không đưa nguyên tiêu đề báo vào ma trận 267 cột.

Ví dụ chạy một phiên độc lập, cần `numpy`, `pandas`, thư viện đọc parquet và `onnxruntime`:

```python
import json
from pathlib import Path
import numpy as np
import pandas as pd
import onnxruntime as ort

# Chạy từ thư mục gốc repository.
deploy_dir = Path("ml/artifacts/vnindex_ultra_v3_onnx_20261108_deploy")
contract = json.loads((deploy_dir / "contract.json").read_text(encoding="utf-8"))
feature_names = contract["inputs"]["features"]["order"]
df = pd.read_parquet("ml/data/super_vnindex_2006_2026/super_dataset.parquet")
row = df.iloc[[-1]]
session = ort.InferenceSession(str(deploy_dir / "model.onnx"), providers=["CPUExecutionProvider"])
outputs = session.run(None, {
    "features": row[feature_names].to_numpy(dtype=np.float64),
    "horizon_sigma": row["horizon_sigma"].to_numpy(dtype=np.float64),
    "previous_ema": np.array([[1/3, 1/3, 1/3]], dtype=np.float64),
    "contiguous": np.array(False, dtype=bool),
})
result = dict(zip([o.name for o in session.get_outputs()], outputs))
print("Điểm [Bear, Sideway, Bull]:", result["class_scores"][0])
print("Mã nhãn:", int(result["prediction"][0]))
```

Ví dụ độc lập không tái hiện cả chuỗi EMA lịch sử. Khi chạy liên tiếp, lưu output `ema` làm `previous_ema` lần sau và đặt `contiguous=True` khi đúng phiên nối tiếp. Không reset về 1/3 mỗi ngày rồi nói đang dùng trạng thái EMA liên tục.

## 15. Cách trình bày và câu hỏi bảo vệ

### 15.1. Đoạn giới thiệu bằng lời dễ hiểu

> Em dự báo VN-Index sau 20 phiên thuộc một trong ba trạng thái tăng vượt ngưỡng, giảm vượt ngưỡng hoặc nằm trong ngưỡng. Mỗi mẫu là một ngày giao dịch. Đầu vào chỉ gồm thông tin đã có đến thời điểm dự báo; đáp án được tạo khi đã quan sát đủ 20 phiên tiếp theo. Em xây các bộ đặc trưng D0–D6 để đánh giá đóng góp của từng nhóm thông tin. Hệ thống cuối trộn điểm nhiều model, rồi làm mượt và hiệu chỉnh. Benchmark lưu của tổ hợp đạt Mean Macro-F1 60,33% giai đoạn 2022–2026, với các giới hạn về lựa chọn cấu hình và khác biệt bản triển khai được nêu riêng.

### 15.2. Mười câu hỏi và cách trả lời ngắn

**1. Tại sao dùng giá tương lai mà không phải ăn gian?** Giá tương lai dùng làm đáp án lịch sử. Nó không nằm trong X và mẫu chỉ được train khi đáp án đã hoàn tất trước mốc đánh giá.

**2. Lợi suất khác giá thế nào?** Giá là mức tại một thời điểm. Lợi suất là tỷ lệ thay đổi giữa hai thời điểm. Dùng tỷ lệ giúp so các giai đoạn có mức điểm khác nhau.

**3. Vì sao dùng logarit?** Log biến tích các tỷ số giá thành tổng, nên cộng log-return từng phiên được log-return cả kỳ. Không phải cứ log là dự báo tốt hơn.

**4. Sigma có ý nghĩa gì?** Nó là thang biến động 20 phiên ước lượng từ lợi suất quá khứ, dùng đặt ngưỡng nhãn theo bối cảnh. Nó không cho biết hướng thị trường.

**5. D0–D6 có phải bảy nhãn?** Không, đó là các bộ cột X chồng lấn. Nhãn y của phân loại luôn là ba lớp; nhánh hồi quy học số z liên quan cùng tương lai.

**6. Sao không train một model với tất cả cột?** Có thử bộ nhiều cột. Các bộ con giúp kiểm tra nguồn thông tin và có thể giảm nhiễu; tổ hợp có thể bổ sung dự báo nhưng hiệu quả phải đo ngoài Train.

**7. Tổ hợp có phải nối model A vào B?** Không trong cấu hình này. Các model đưa điểm ba lớp rồi trộn theo trọng số, sau đó mới làm mượt/hiệu chỉnh.

**8. Tin tức có dùng AI ngôn ngữ không?** Phần hiện tại dùng tiêu đề+tóm tắt và từ điển từ khóa, tổng hợp điểm theo ngày; không dùng model ngôn ngữ đọc toàn văn.

**9. Macro-F1 60,33% có nghĩa đúng 60,33% số ngày?** Không. Đó là trung bình F1 của ba lớp rồi trung bình theo năm. Tỷ lệ đoán đúng là Accuracy; Pooled Macro-F1 lại có cách gộp khác.

**10. ONNX có chắc giữ nguyên kết quả benchmark?** Không thể khẳng định chỉ từ PASS chạy được. Script có thay thuật toán một nhánh và xấp xỉ bước chuyển điểm nên cần đánh giá tương đương/tái đánh giá.

### 15.3. Tự kiểm tra trước khi học phần nâng cao

1. “20 phiên vừa qua tăng 3%” là đầu vào hay nhãn? **Đầu vào.**
2. “Sau 20 phiên, lợi suất vượt +σ” xác định gì? **Nhãn Bull của mẫu ban đầu.**
3. Close_t là gì? **Điểm đóng cửa phiên đang xét.**
4. Hôm nay có biết Close_(t+20) không? **Chưa.**
5. Đổi D0 sang D1 thay gì? **Bộ cột đầu vào.**
6. Tổ hợp trộn gì? **Điểm dự báo của các model.**
7. Trọng số model lớn hơn ảnh hưởng thế nào? **Ảnh hưởng lớn hơn vào điểm chung.**
8. Tỷ lệ mã trên MA20 từ 40% lên 55% tăng bao nhiêu? **15 điểm phần trăm, tương đối tăng 37,5%.**

## 16. Bản đồ file: muốn kiểm chứng thì mở đâu?

Các đường dẫn dưới đây tính từ thư mục `ml/` chứa tài liệu này.

| File | Dùng kiểm tra gì? |
|---|---|
| [coverage.csv](data/team_vnindex_2006_20261029/coverage.csv) | Nguồn giá, số dòng, ngày đầu/cuối, phạm vi vốn hóa từng mã |
| [README kho giá](data/team_vnindex_2006_20261029/README.md) | Mô tả nguồn và giới hạn dữ liệu giá |
| [collect_vnindex_external_2006_2026.py](collect_vnindex_external_2006_2026.py) | Endpoint, cách tải tin/định giá/vĩ mô và từ điển sentiment |
| [Kho dữ liệu ngoài](data/external_2006_2026/) | CSV quốc tế, định giá, sentiment và archive tin |
| [build_vnindex_super_dataset.py](build_vnindex_super_dataset.py) | Công thức chỉ báo, nối dữ liệu và `compute_targets` tạo nhãn |
| [feature_groups.json](data/super_vnindex_2006_2026/feature_groups.json) | Danh sách cột chính xác D0–D6, nguồn chốt số cột |
| [super_dataset.parquet](data/super_vnindex_2006_2026/super_dataset.parquet) | Bảng theo ngày gồm đặc trưng và cột phụ trợ/nhãn |
| [train_vnindex_super_ensemble.py](train_vnindex_super_ensemble.py) | `mature_train_ids`, tiền xử lý, classifier, bộ cột Analog Macro |
| [train_vnindex_ultra_v2.py](train_vnindex_ultra_v2.py) | Thử nghiệm D6, hồi quy z, CDF Student-t, KNN |
| [build_final_vnindex_champion.py](build_final_vnindex_champion.py) | Trọng số benchmark, EMA, gate, development 4-fold và bootstrap |
| [full_evaluation_report.json](reports/vnindex_super_ensemble_20261107/full_evaluation_report.json) | Cấu hình, số đo, confusion matrix và các phép so sánh đã lưu |
| [export_vnindex_ultra_v3_onnx.py](export_vnindex_ultra_v3_onnx.py) | Train cuối, khác biệt nhánh và bước xấp xỉ trong ONNX |
| [contract.json](artifacts/vnindex_ultra_v3_onnx_20261108_deploy/contract.json) | Thứ tự 267 cột, kiểu dữ liệu, số mẫu train, mã lớp |
| [verification.json](artifacts/vnindex_ultra_v3_onnx_20261108_deploy/verification.json) | Thông tin lần kiểm tra chạy ONNX đã lưu |

Báo cáo Markdown cũ có số liệu/mô tả chưa khớp, như 18.230 bài báo hoặc gọi 275 cột là D6. Khi có khác biệt, đối chiếu file dữ liệu, danh sách cột, cấu hình và JSON tương ứng. Không dùng tổng số cột bảng parquet thay số đặc trưng vì bảng có thể chứa Date/nhãn/cột quản lý.

<a id="thuat-ngu"></a>

## 17. Bảng tra thuật ngữ nhanh

| Từ | Nghĩa để đọc tài liệu |
|---|---|
| Input / X | Thông tin đưa vào để dự báo |
| Feature | Một đặc trưng/cột đầu vào |
| Feature engineering | Tính đặc trưng từ dữ liệu gốc |
| Label / y | Đáp án của mẫu phân loại |
| Target | Đại lượng cần học; có thể là nhãn y hoặc số z |
| Horizon | Khoảng thời gian cần dự báo, ở đây 20 phiên |
| Train | Huấn luyện trên mẫu lịch sử đủ đáp án |
| Fit | Học tham số hoặc thống kê từ dữ liệu được phép |
| Transform | Áp cách xử lý đã fit vào dữ liệu |
| Predict / Inference | Chạy model đã học để dự báo |
| Baseline | Cấu hình làm mốc so sánh |
| Benchmark | Bộ dữ liệu/giao thức đánh giá để so sánh |
| Classifier | Model dự đoán lớp |
| Regressor | Model dự đoán con số liên tục |
| Ensemble | Kết hợp nhiều model |
| Weight | Trọng số; phải nói rõ của mẫu, lớp hay model |
| Seed | Giá trị điều khiển ngẫu nhiên |
| Leakage | Dùng thông tin không được phép biết trong giả lập |
| Mature label | Đáp án đã đủ thời gian để biết |
| Purge | Loại mẫu gần biên có kỳ nhãn chạm giai đoạn sau |
| Walk-forward | Dịch mốc thời gian: học quá khứ, đánh giá phía sau |
| Fold | Một lượt chia train/đánh giá |
| Refit | Train lại ở mốc cập nhật |
| Missing / NaN | Giá trị thiếu, khác số 0 |
| Imputation | Điền giá trị thiếu |
| Scaling | Đổi thang đo các cột |
| Proxy | Đại lượng đại diện gần đúng |
| Momentum | Động lượng: mức/độ mạnh chuyển động gần đây |
| Mean reversion | Giả thuyết xu hướng quay về một mức nền |
| Regime | Bối cảnh/trạng thái thị trường |
| Macro | Yếu tố vĩ mô/thị trường bên ngoài |
| Gate | Quy tắc điều kiện hiệu chỉnh kết quả |
| Prior | Tần suất/xác suất lớp trước khi xét mẫu mới; trong code thường lấy từ Train |
| Calibration | Mức khớp giữa điểm xác suất và tần suất thực tế |
| Point-in-time | Dữ liệu đúng với những gì đã có tại thời điểm lịch sử |
| ONNX | Định dạng lưu các phép tính của model |
| Contract | Quy ước đầu vào/đầu ra, kiểu dữ liệu và thứ tự cột |

Nếu một công thức còn khó, hãy tự hỏi ba câu: **đầu vào của phép tính là gì, kết quả đo điều gì, và thời điểm đó đã biết các đầu vào chưa?**
