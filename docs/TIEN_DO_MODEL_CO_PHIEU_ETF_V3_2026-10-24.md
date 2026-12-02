# Model cổ phiếu và ETF — kết quả lượt V3 ngày 24/10/2026

**Đã train thêm 12 cấu hình, bổ sung kiểm định và kiểm tra ảnh hưởng của quy mô vốn. Chưa có cấu hình mới vượt bản đang giữ. Không thay bản điểm trên web và không chỉnh model xu hướng thị trường.**

## Đọc phần này trước: các chỉ số có nghĩa gì?

Báo cáo trả lời ba câu hỏi khác nhau:

1. Model có xếp mã tốt lên trước mã kém không? Đọc **IC**.
2. Lấy thứ hạng đó để chia vốn thì danh mục có tốt hơn sau chi phí không? Đọc **lợi nhuận, rủi ro và mức điều chỉnh ML**.
3. Kết quả có ổn định, đáng tin và thực hiện được không? Đọc **các giai đoạn kiểm tra, khoảng bất định, tiền mặt và giới hạn lô**.

Điểm model, IC và lợi nhuận không dùng chung đơn vị. Không thể đọc một số rồi suy ra hai số còn lại.

### 1. Model đang dự báo điều gì?

**Điểm model — `prediction`, `ordinal_score`:** điểm dùng để xếp thứ tự các mã. Điểm cao hơn nghĩa là model ưu tiên mã đó hơn trong rổ đang xét. Điểm 0,08 không có nghĩa sẽ lãi 8% hoặc có 8% khả năng tăng. Điểm âm cũng không tự có nghĩa giá sẽ giảm.

**Kỳ hạn 20 phiên:** đặc trưng lấy đến phiên phát tín hiệu; nhãn nghiên cứu đo thay đổi giá từ mở cửa phiên tiếp theo đến mở cửa sau 20 khoảng phiên giao dịch. Nhãn cần 21 giá mở cửa tương lai để xác định cả điểm vào và điểm ra.

**Lợi suất — `realized`:** giá ra chia giá vào, trừ 1. Ví dụ mua tại 100, giá ra 110 thì lợi suất giá là 10%, trước chi phí.

**Lợi suất vượt chỉ số — `target`:** lợi suất mã trừ lợi suất VN-Index trong cùng khoảng thời gian. Mã tăng 10%, chỉ số tăng 6% thì vượt chỉ số 4 điểm phần trăm. Trong cùng một ngày phát tín hiệu, mọi mã cùng trừ một lợi suất chỉ số, nên thứ tự lợi suất vượt chỉ số cũng là thứ tự lợi suất giá.

Đây là model xếp hạng tương đối. Nếu A giảm 1%, B giảm 3%, C giảm 5%, model xếp A > B > C vẫn đúng thứ tự dù cả ba mã đều giảm. Model xu hướng thị trường là phần khác.

### 2. IC — chỉ số quan trọng nhất trong bảng chọn model

**Rank IC — `rank_ic`:** tương quan Spearman giữa thứ hạng model dự báo và thứ hạng kết quả thực tế. Code tính riêng từng ngày phát tín hiệu, rồi lấy trung bình theo ngày.

| Giá trị | Cách hiểu |
|---|---|
| +1 | Thứ tự dự báo khớp hoàn toàn thứ tự kết quả trong rổ được chấm |
| Gần 0 | Không thấy quan hệ thứ hạng rõ theo thước đo này |
| -1 | Thứ tự dự báo ngược hoàn toàn thứ tự kết quả |

Ví dụ model dự báo A > B > C. Thực tế A tăng 10%, B tăng 4%, C giảm 2% thì IC ngày đó bằng +1. Nếu kết quả đổi ngược thành C tốt nhất, B thứ hai, A kém nhất thì IC bằng -1.

**IC validation trung bình:** mỗi giai đoạn kiểm tra có IC trung bình riêng; bảng chọn model lấy trung bình của ba giai đoạn, mỗi giai đoạn có trọng số bằng nhau.

Số thật của bản đang giữ:

| Giai đoạn kiểm tra | IC trung bình |
|---|---:|
| Nửa đầu 2023 | -0.027811 |
| Nửa cuối 2023 | -0.112811 |
| Nửa đầu 2024 | +0.263209 |

Trung bình ba số trên là **0,040862**. Có hai giai đoạn âm và một giai đoạn dương mạnh kéo trung bình lên. Vì vậy, số trung bình dương chưa chứng minh model ổn định.

**0,040862 không phải độ chính xác 4,09%, cũng không phải lợi nhuận 4,09%.** Không có ngưỡng IC duy nhất để tự kết luận một model tốt cho mọi bài toán. Cần xem độ ổn định và kết quả sau chi phí.

**`all`, `stocks`, `etfs`:** IC tính trong cả rổ, riêng cổ phiếu và riêng ETF. Mỗi rổ được xếp lại thứ hạng riêng, nên không lấy trung bình hai nhóm để ra IC cả rổ. Rổ ETF chỉ có 3 mã nên kết quả từng ngày rất nhạy với một thay đổi thứ tự.

**Chênh lệch nhóm đầu và cuối — `top_minus_bottom`:** lấy lợi suất vượt chỉ số trung bình của nhóm được xếp cao nhất, trừ nhóm thấp nhất. Code lấy khoảng một phần ba số mã mỗi bên. Giá trị 0,02 nghĩa là nhóm đầu hơn nhóm cuối trung bình 2 điểm phần trăm trong kỳ hạn được chấm. Đây chưa phải lợi nhuận danh mục đã khớp lệnh và chưa trừ chi phí; các kỳ hạn chồng lấn không được cộng thẳng thành lợi nhuận năm.

### 3. Chia vốn và lợi nhuận danh mục

Có hai mốc so sánh dễ nhầm:

- **Đối chứng model — `baseline`:** model Ridge cũ đang được giữ, dùng để so chất lượng xếp hạng với model mới.
- **Phân bổ lịch sử — `historical`:** cách chia vốn theo lợi suất và rủi ro ước lượng từ giá quá khứ, dùng để so hiệu quả danh mục. Nó không phải chính model Ridge ở dòng trên.

**Tỷ lệ điều chỉnh ML — `blend`:** tỷ lệ kết hợp giữa phân bổ lịch sử và phân bổ dựa trên điểm model từng mã. Công thức là `(1 - blend) × phân bổ lịch sử + blend × phân bổ ML`.

Ví dụ phân bổ lịch sử là A 40%, B 60%; phân bổ ML là A 70%, B 30%. Dùng ML 50% cho kết quả A 55%, B 45% trong phần vốn cổ phiếu.

**Chọn ML 0% nghĩa là giữ phân bổ lịch sử. Không có nghĩa bỏ toàn bộ cổ phiếu, giữ toàn bộ tiền mặt hoặc tắt model xu hướng thị trường.** Khi `blend = 0`, dòng danh mục `model` trùng với `historical`; không được coi lợi nhuận dòng đó là thành tích dự báo của ML.

| Tên trong JSON | Định nghĩa trong báo cáo này | Ví dụ cách đọc |
|---|---|---|
| `total_return` | NAV cuối chia vốn đầu, trừ 1; đã phản ánh chi phí giả định của mô phỏng | 0,10 là tăng 10% trong toàn giai đoạn, không tự là 10%/năm |
| `max_drawdown` | Mức giảm lớn nhất từ một đỉnh NAV đã đạt tới một đáy sau đó | -0,20 là từng giảm 20% từ đỉnh; cuối kỳ vẫn có thể lãi |
| `annual_volatility` | Độ lệch chuẩn lợi suất từng phiên, quy đổi năm bằng căn bậc hai của 252 | 0,15 là mức biến động quy đổi khoảng 15%/năm; không phải lãi kỳ vọng hay giới hạn thua lỗ |
| `fees` | Tổng chi phí giao dịch giả định đã trừ trong mô phỏng, đơn vị đồng | 500000 là khoảng 500 nghìn đồng; không phải biểu phí thật của một công ty chứng khoán |
| `turnover` | Tổng giá trị mua cộng giá trị bán chia vốn ban đầu, tính cho toàn giai đoạn | Vốn 100 triệu, mua 100 triệu rồi bán 100 triệu thì bằng 2; chưa quy đổi theo năm |
| `mean_net_advantage`, `advantage` | Chênh lệch lợi nhuận danh mục dùng ML so với phân bổ lịch sử sau chi phí giả định | 0,03 là hơn 3 điểm phần trăm; số âm là kém hơn |

Các cách chia vốn đối chiếu khác: `equal` là chia đều, `momentum` ưu tiên mã có động lượng 60 phiên cao theo quy tắc cố định, `buy_hold` mua theo phân bổ ban đầu rồi giữ. Đây là các phương án so sánh, không phải các model mới đã được phê duyệt.

### 4. NAV và tiền mặt trong bảng quy mô vốn

**NAV:** tổng giá trị danh mục tại thời điểm đo. Trong mô phỏng này, NAV gồm cổ phiếu được định giá, tiền mặt đã thanh toán và tiền bán đang chờ về.

| Tên trong JSON | Ý nghĩa |
|---|---|
| `terminal_cash` | Tiền mặt đã thanh toán ở cuối giai đoạn, đơn vị đồng |
| `terminal_unsettled` | Tiền bán đang chờ thanh toán ở cuối giai đoạn, đơn vị đồng |
| `mean_settled_cash_fraction` | Tính tiền mặt đã thanh toán / NAV cho từng phiên, rồi lấy trung bình |
| `terminal_settled_cash_fraction` | Tiền mặt đã thanh toán / NAV tại cuối giai đoạn |

**58,35% trong bảng không phải lãi 58,35%.** Nó cho biết cách chia đều giữ trung bình 58,35% NAV bằng tiền mặt đã thanh toán trong giai đoạn mô phỏng. Cũng không có nghĩa lúc nào tiền mặt cũng đúng 58,35 triệu, vì NAV thay đổi theo thời gian.

Ví dụ có 100 triệu chia cho 33 mã, mỗi mã khoảng 3 triệu. Nếu một cổ phiếu giá 50.000 đồng thì một lô 100 cổ phiếu cần 5 triệu. Phần vốn 3 triệu chưa mua được lô đó theo quy tắc mô phỏng, nên tiền có thể bị để lại. Đây là lý do cần xem quy mô vốn khi đánh giá lợi nhuận.

### 5. Độ đáng tin và các thuật ngữ kiểm tra

| Thuật ngữ | Định nghĩa và cách đọc |
|---|---|
| Training | Dữ liệu dùng để học tham số của model |
| Validation | Các đoạn thời gian dùng để chọn cấu hình và mức dùng ML |
| Development | Các giai đoạn lịch sử đã từng được xem khi nghiên cứu; không gọi là dữ liệu kiểm chứng hoàn toàn mới |
| Fold | Một đoạn kiểm tra theo thời gian, ví dụ nửa đầu 2023 |
| Forward / prospective | Phát dự báo trước, rồi chờ kết quả thực sự xảy ra để chấm; không chọn lại model bằng chính kết quả đó |
| `rows`, `labeled_rows` | Số dòng mã-ngày dự báo và số dòng có nhãn đủ điều kiện chấm; 3.300 dòng có thể chỉ là 33 mã × 100 ngày |
| `ranked_dates` | Số ngày đủ điều kiện tính IC; nhiều dòng mã-ngày không có nghĩa có bấy nhiêu phép thử độc lập |
| `ic_interval_20`, `ic_interval_60` | Khoảng bất định xấp xỉ 95% từ lấy mẫu lại theo khối 20 hoặc 60 phiên. Đây không phải hai kỳ hạn dự báo mới và không phải xác suất model sẽ có lãi |
| `low`, `high` | Hai đầu khoảng bất định. Khoảng cắt qua 0 nhắc rằng chưa có kết luận vững về dấu của IC bằng phép ước lượng này; khoảng không cắt 0 cũng không tự đủ để duyệt triển khai |
| `paired_ic_advantage`, `paired_advantage` | IC model mới trừ IC đối chứng trên cùng ngày. Dương là tốt hơn theo xếp hạng; không phải chênh lệch lợi nhuận |
| 34 test qua | Các kiểm tra mã và tính nhất quán qua; không có nghĩa 34 giao dịch có lãi hoặc model dự báo chính xác |
| Parity, sai số Java khoảng 1e-8 | Python và Java chạy cùng model cho điểm gần như nhau; không phải sai số dự báo giá tương lai |
| SHA256, checksum | Mã kiểm tra nội dung file để biết có thay đổi hay không; không đo chất lượng đầu tư |

**Cách đọc kết luận hiện tại:** model cũ vẫn đứng đầu theo tiêu chí lựa chọn; 12 cấu hình mới chưa đủ để thay thế. Mức dùng ML tốt nhất vẫn là 0% trong phép chọn sau chi phí. Vì vậy báo cáo chưa chứng minh được model xếp hạng đem lại lợi ích phân bổ vốn ổn định.

## Hai nhánh đã thực hiện

### V3: đặc trưng và học thích nghi

- 8 cấu hình: 4 Ridge và 4 LightGBM, so với Ridge hiện có làm đối chứng.
- 24 đặc trưng: thêm động lượng bỏ qua tháng gần nhất, động lượng chia theo biến động, lợi suất tương đối đã xét beta, vị trí giá đóng cửa trong phiên và tương tác giữa giá/khối lượng/trạng thái thị trường.
- Học lại mỗi 20 phiên; mẫu được cân bằng theo ngày và ưu tiên thông tin gần đây bằng trọng số có half-life cố định, quy đổi tương đương 126 phiên từ số ngày lịch.
- Cấu hình, quy tắc chọn model, hash source và snapshot được lưu trước khi fit. Bản đối chứng vẫn được quyền thắng; không bắt buộc chọn model mới.

### Tách phần học cho cổ phiếu và ETF

- 4 cấu hình Ridge với hai phần học riêng và thêm thứ hạng trong từng nhóm.
- Nhãn vẫn là thứ hạng trong cả rổ, giúp hai phần dự báo dùng cùng thang điểm tương đối; không chuyển điểm thành xác suất tăng.
- Động cơ là kết quả ETF trong các giai đoạn development cũ có dấu hiệu kém ổn định. Đây là dùng lịch sử đã xem để hình thành giả thuyết, không phải kiểm chứng độc lập.
- Chỉ xét thay đối chứng khi IC trung bình validation của cả rổ, nhóm cổ phiếu và nhóm ETF đều không giảm. Không thay điều kiện sau khi xem kết quả.

## Kết quả lựa chọn

IC ở đây đo mức phù hợp giữa thứ hạng dự báo và thứ hạng kết quả, không phải tỷ lệ dự đoán đúng.

| Nhánh | IC validation trung bình tốt nhất |
|---|---:|
| Bản Ridge đang giữ | 0,040862 |
| V3 — 8 cấu hình mới | 0,040718 |
| Tách phần học — 4 cấu hình mới | 0,032125 |

Cả hai nhánh giữ lại đối chứng cũ theo tiêu chí định trước. Chênh lệch nhỏ giữa hai số đầu không được diễn giải thành kết luận thống kê model mới kém hơn chắc chắn; kết quả chỉ không đủ để chọn thay thế theo quy tắc đã khóa.

Chọn tỷ lệ điều chỉnh bằng ML trên validation, sau phí, trong các mức 0%, 25%, 50%, 75% vẫn chọn **0%**. Đã lưu kết quả riêng của mức 50% để kiểm tra tín hiệu, không dùng kết quả development này để chọn lại tham số.

ONNX giữ lại có SHA256 `067344a9fbe092dee4712f9553fed4e9813d75b106a306a6d5f73f07365845a9`, giống đúng artifact Ridge đang giữ. Không gọi artifact này là một model tốt hơn chỉ vì được xuất lại trong thư mục V3.

## Nâng kiểm định

- Đặc trưng dùng dữ liệu đến ngày phát tín hiệu. Có test thay toàn bộ giá/khối lượng tương lai và xác nhận đặc trưng quá khứ không đổi.
- Mỗi lần fit chỉ dùng nhãn đã kết thúc trước ranh giới dự báo. Có test thay nhãn tương lai và xác nhận dự báo hiện tại không đổi.
- Nhãn dùng chấm điểm trong lượt này phải hoàn tất trước cuối từng fold, áp dụng giống nhau cho bản cũ và mới.
- Vì cách cắt nhãn ở cuối fold development chặt hơn bảng cũ, không so trực tiếp số IC development V3 với số trong báo cáo V2 để tuyên bố cải thiện. So sánh cặp dùng cùng ngày trong chính lượt V3.
- Bổ sung khoảng bất định bằng moving-block bootstrap 20 và 60 phiên, thay vì coi các nhãn 20 phiên chồng lấn là các quan sát độc lập. Đây là mô tả độ bất định trên lịch sử đã xem, không tạo ra holdout mới.

Toàn bộ các giai đoạn 2023–2026 dưới đây đã từng được xem trong nghiên cứu trước. Chưa có nhãn tương lai mới để xác nhận lợi thế thật.

## Kiểm tra quy mô vốn và lô cổ phiếu

Đã tạo ledger nghiên cứu riêng có tham số vốn ban đầu. Chạy mặc định 100 triệu cho kết quả giống hệt ledger cũ; không ghi đè ledger và các báo cáo cũ.

Với cùng dự báo, quy tắc lô 100, phí và giả định thanh toán, tỷ lệ tiền mặt đã thanh toán trung bình trên NAV trong mô phỏng cả rổ 33 mã:

| Vốn ban đầu | Chia đều | Phân bổ lịch sử |
|---|---:|---:|
| 100 triệu | 58,35% | 10,81% |
| 300 triệu | 21,97% | 5,64% |
| 1 tỷ | 8,27% | 4,03% |

Kết quả so sánh danh mục chịu ảnh hưởng lớn bởi quy mô vốn và việc làm tròn lô. Không được quy toàn bộ chênh lệch lợi nhuận với cách chia đều thành chất lượng dự báo. Kiểm tra vốn là chẩn đoán, không dùng để chọn một số vốn làm đẹp kết quả hoặc đổi chính sách model. Mức dùng ML 50% vẫn không vượt phân bổ lịch sử trên cả ba mức vốn trong tập cả rổ đã kiểm tra.

Ledger này vẫn chỉ là mô phỏng: giá điều chỉnh của nguồn và giả định khớp/ thanh toán chưa được chứng nhận. Việc dùng dữ liệu volume toàn phiên để xác nhận một phiên có giao dịch không phải bằng chứng về khả năng khớp ở giá mở cửa trong thực tế. Các hạn chế này tiếp tục chặn phê duyệt.

![So sánh cấu hình và ảnh hưởng quy mô vốn](../ml/reports/equity_v3/20261024_run1/diagnostics.png)

## Bằng chứng và khả năng chạy lại

- `ml/reports/equity_v3/20261024_run1`: protocol, 9 kết quả gồm đối chứng, training boundaries, development, ONNX/fixture, biểu đồ và kiểm tra model thị trường.
- `ml/reports/equity_v3_cohorts/20261024_run1`: protocol, 5 kết quả gồm đối chứng và kết quả tách nhóm.
- `ml/reports/equity_capital/20261024_run1`: protocol và 12 trường hợp vốn/tỷ lệ ML/phạm vi mã.
- `ml/reports/equity_paper/20261024_pending/grade/grade.json`: dự báo giấy cũ vẫn chờ nhãn, hiện snapshot có 0/21 giá mở cửa tương lai cần thiết.
- 34 bài equity qua, gồm kiểm tra tính nhân quả, tách nhóm, ONNX hai phần học, giữ nguyên kết quả ledger cũ khi dùng vốn mặc định, không vay tiền và lô 100.
- Java dùng đúng ONNX Runtime 1.17.1 trong backend: 33 mã qua parity, sai số lớn nhất khoảng 1,02e-8. Đây là tính nhất quán kỹ thuật của artifact giữ lại, không phải chứng minh chất lượng dự báo.
- 45 checksum tài nguyên/cấu hình/mã optimizer và bản điểm web không đổi. Container, image, thời điểm khởi động backend cũng không đổi; không redeploy ứng dụng trong lượt này.

Lệnh chạy từ gốc repo, dùng image nghiên cứu hiện có và **thư mục output mới**:

```bash
docker run --rm --cpus=2 --memory=2g --user "$(id -u):$(id -g)" \
  -v "$PWD:/workspace:ro" -v "$PWD/ml/reports/equity_v3:/reports" \
  equifolio-equity-research ml/equity_v3.py \
  --snapshot ml/data/research/equity_20261023_close_v3 --output /reports/NEW_RUN
```

Tương tự với `equity_v3_cohorts.py` và output riêng. `equity_capital_review.py` nhận thêm `--predictions PATH_TO_PREDICTIONS_CSV`. Tất cả từ chối ghi đè output đã tồn tại.

## Việc còn thiếu để phê duyệt

Cần nhiều đợt dự báo phát trước phiên giao dịch với nhãn đã hoàn tất, review phương pháp điều chỉnh giá/cổ tức/chia tách, xử lý thiên lệch rổ hiện tại và kiểm tra thực thi. Train thêm trên cùng lịch sử đã xem không thay thế được các điều kiện này. Bản điểm và cơ chế chia vốn trên web giữ nguyên.
