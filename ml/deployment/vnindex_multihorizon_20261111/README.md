# Gói dự đoán VN-Index: T20, T60, T120

Thư mục này dành để chép lên server. Mỗi kỳ hạn có một file ONNX riêng. T20 là 20 phiên giao dịch, T60 là 60 phiên, T120 là 120 phiên; tương ứng khoảng 1, 3, 6 tháng, không phải số ngày lịch cố định.

**Trạng thái: gói để tích hợp thử nghiệm.** T60 đạt Mean Macro-F1 30,38%, pooled 32,55%; T120 đạt Mean 19,32%, pooled 22,12%. T120 còn thấp hơn baseline luôn đoán lớp phổ biến nhất của Train (26,32% pooled). T60 cũng có các năm rất yếu. Chưa đề xuất dùng hai bản này làm cơ sở quyết định giao dịch hoặc giới thiệu là các bản đạt F1 6x. Xem đầy đủ từng năm trong `evaluation_summary.json`.

## 1. Có gì trong gói?

- `models/T20/model.onnx`: bản export có sẵn, giữ nguyên trọng số.
- `models/T60/model.onnx`, `models/T120/model.onnx`: hai bản train mới với nhãn đúng kỳ hạn.
- `models/T*/contract.json`: thứ tự cột, kiểu dữ liệu, định nghĩa đầu ra, ngày train, checksum.
- `models/T60/evaluation.json`, `models/T120/evaluation.json`: điểm kiểm tra ngoài mẫu theo từng năm và điểm gộp.
- `models/T60/model_parameters.json`, `models/T120/model_parameters.json`: tham số thật của các bộ học và cấu hình tổ hợp cuối.
- `inference.py`: hàm gọi model và lệnh chạy mẫu.
- `examples/`: ba phiên liên tiếp, đầu vào thật và đầu ra tham chiếu cho từng kỳ hạn.
- `verify_bundle.py`: kiểm tra toàn vẹn file, dự đoán, trạng thái và các trường hợp đầu vào sai.
- `training_provenance.json`: dấu vân tay dữ liệu/code và giới hạn của quy trình đánh giá.

**Điểm 60,33% Mean Macro-F1 / 64,68% pooled là số của một cấu hình T20 lịch sử khác. Chưa đánh giá lại ngoài mẫu đúng graph ONNX T20 trong gói này.** Bản export thay nhánh XGBoost bằng LightGBM và xấp xỉ cách đổi dự đoán hồi quy sang điểm lớp. Vì vậy không được giới thiệu cả ba file là “model F1 6x”. T60/T120 có số đo riêng trong các file đánh giá.

## 2. Cài trên server

Đã kiểm tra với Python 3.10, NumPy 2.2.6, ONNX Runtime 1.23.2 trên Linux/WSL CPU. Không cần GPU, LightGBM, XGBoost, sklearn hay dữ liệu train để chạy dự đoán.

```bash
cd vnindex_multihorizon_20261111
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python verify_bundle.py
python inference.py --horizon 60 --input examples/T60_single.json --state state/T60.json
```

`T60_single.json` là một phiên, còn `T60.json` là mảng ba phiên để kiểm tra. Đổi `--horizon` sang 20 hoặc 120 và dùng đúng file mẫu tương ứng. Chạy lại cùng một phiên với cùng dữ liệu sẽ trả lại kết quả cũ, không làm mượt lần thứ hai.

Gói là thư viện và CLI tham chiếu; ứng dụng server gọi hàm dưới đây từ route/service hiện có. Không có bước tự mở cổng hay tự đăng lên server.

```python
from inference import Forecaster

model = Forecaster(60)  # Khởi tạo một lần cho mỗi kỳ hạn.
result, next_state = model.predict(payload, state=previous_state)
# Lưu next_state để dùng cho phiên kế tiếp.
```

Phải tuần tự hóa việc đọc–ghi trạng thái cho mỗi kỳ hạn khi có nhiều request/worker. CLI ghi file qua đổi tên tệp tạm; phần khóa đồng thời và lưu DB thuộc ứng dụng tích hợp.

## 3. Dữ liệu cần đưa vào

Mỗi request gồm:

```json
{
  "date": "2026-10-26",
  "previous_trading_date": "2026-10-23",
  "horizon_sigma": 0.08,
  "features": {"ten_cot_theo_contract": 1.23}
}
```

Đoạn JSON trên chỉ minh họa cấu trúc. Khi chạy thật, `features` phải có **đủ 267 khóa đúng tên** trong `contract.json → inputs → features → order`; lấy file trong `examples/` để xem request hoàn chỉnh. Thiếu, thừa khóa, vô cực, toàn bộ cột trống hoặc sigma không dương đều bị từ chối. Giá trị không thu thập được dùng `null`, không tự điền bằng 0. Khi gọi ONNX trực tiếp, chuyển `null` sang NaN và xếp cột đúng thứ tự hợp đồng.

267 cột là hợp của D0–D6 mà các nhánh cần; riêng D6 có 257 cột. Các cột nhãn, lợi suất tương lai và ngày kết thúc nhãn **không** được đưa vào features.

Server phải tính các đặc trưng giống quy trình huấn luyện, dựa trên thông tin đã có đến hết phiên `date`. Model này nhận **đặc trưng đã tính**, không nhận trực tiếp vài cột OHLCV hay văn bản bài báo. Mã chuẩn bị dữ liệu nằm ở `ml/build_vnindex_super_dataset.py` trong repository; cần dữ liệu nguồn và các script phụ thuộc của repository để tái tạo đầy đủ. Gói này không chứa bộ thu thập tin tức hay dịch vụ tự cập nhật dữ liệu.

Giá/khối lượng/chỉ báo phải dùng đúng đơn vị của pipeline gốc. Tin tức, quốc tế và dữ liệu công bố phải giữ quy tắc trễ của pipeline. Gói không tự xác minh thời điểm công bố dữ liệu do server truyền vào.

### `horizon_sigma` tính thế nào?

Với kỳ hạn H đã chọn, dùng 21 mức đóng cửa gần nhất để có 20 lợi suất ngày:

1. Mỗi lợi suất ngày là `ln(Close_hôm_nay / Close_phiên_trước)`.
2. Tính độ lệch chuẩn mẫu của 20 số đó (`ddof=1`).
3. Nhân kết quả với `sqrt(H)`.

Ví dụ độ lệch chuẩn ngày là 0,01 thì T60 dùng `0,01 × sqrt(60) ≈ 0,07746`; T120 dùng khoảng 0,10954. Truyền dưới dạng số thập phân, không nhân 100. Đây là cách đặt ngưỡng nhãn theo biến động, dựa trên giả định quy mô căn bậc hai của thời gian; không bảo đảm biến động tương lai đúng bằng số này.

Không dùng giá tương lai để tính sigma hoặc features. Giá tương lai chỉ phục vụ **tạo nhãn khi train/đánh giá**.

## 4. Nhãn và kết quả

Nhãn train được tạo riêng với H = 60 hoặc 120:

`R_H = ln(Close_sau_H_phiên / Close_hôm_nay)`.

| Nhãn `prediction` | `signal` | Điều kiện lúc tạo nhãn train |
| --- | --- | --- |
| 0 = bear | -1 | `R_H < -horizon_sigma` |
| 1 = sideway | 0 | `-horizon_sigma ≤ R_H ≤ horizon_sigma` |
| 2 = bull | +1 | `R_H > horizon_sigma` |

Đây là phân loại giảm/đi ngang/tăng theo ngưỡng biến động, không dự báo chính xác giá VN-Index sau H phiên. `class_scores` gồm ba điểm chuẩn hóa có tổng 1; chưa hiệu chỉnh xác suất nên không diễn giải 0,7 thành “chắc chắn đúng 70%”. Chọn lớp có điểm cao nhất.

`previous_ema`/`ema` là trạng thái làm mượt điểm của các phiên trước, không phải nhãn tương lai. **Lưu riêng theo kỳ hạn và phiên bản model.** Khi đổi model phải khởi tạo lại hoặc phát lại lịch sử đúng model mới. `previous_trading_date` phải lấy từ lịch giao dịch thực, không lấy ngày lịch hôm trước. Hàm tự cold-start nếu không có state hoặc state không thuộc phiên liền trước; ngày lùi, state sai kỳ hạn/phiên bản và cùng ngày nhưng đổi đầu vào sẽ bị từ chối.

Để khởi động server có trạng thái ổn định hơn, phát lại các phiên lịch sử liên tiếp bằng model đang dùng, theo thứ tự thời gian, rồi mới dự đoán phiên hiện tại. Không tạo state bằng cách lấy nhãn thật hoặc giá tương lai.

## 5. Hai model mới được train và test thế nào?

Script train: `ml/train_vnindex_long_horizons.py`. Báo cáo gốc: `ml/reports/multihorizon_ensemble_20261111/`.

- Giữ bảng đặc trưng lịch sử 5.187 phiên từ 03/01/2006 đến 28/10/2026, tạo lại nhãn H60/H120 từ giá đóng cửa. Đã kiểm tra công thức tái tạo đúng nhãn T20 cũ.
- Bỏ 59 phiên khởi động đầu; bỏ mẫu chưa có đủ H phiên tương lai. Vì vậy T120 có ít mẫu train có nhãn hơn T60.
- Kiểm tra mở rộng theo từng năm 2022–2026. Mọi nhãn train phải kết thúc **trước** phiên test đầu tiên. Khoảng loại ở cuối train phụ thuộc H, không cố định 20 phiên.
- Mỗi fold có tập validation 252 phiên gốc với nhãn đã hoàn thành trước test. Train bên trong cũng loại các nhãn kết thúc chạm/sau validation. Chọn trong 24 cấu hình đã định sẵn: 3 cách gộp nhánh × 4 độ làm mượt × 2 bộ hệ số lớp. Không chọn cấu hình dựa trên F1 của năm test.
- Cả điền thiếu, chuẩn hóa, trọng số lớp, KNN và các cây đều được fit từ phần train hợp lệ. Trạng thái EMA khởi tạo lại ở đầu mỗi năm test. Không train lại trong năm.
- Chạy toàn bộ chuỗi test qua ONNX của từng fold; kiểm tra khớp dự đoán Python. Sau đánh giá, train bản cuối trên toàn bộ mẫu đã có nhãn đến 28/10/2026, chọn cấu hình bằng validation lịch sử một lần nữa.

Mỗi bản gồm 11 LightGBM phân loại, 1 LightGBM hồi quy và một nhánh KNN tương đồng lịch sử. Nhánh D1/D2 có ba seed mỗi nhánh. Các cây dùng 100 hoặc 120 vòng boosting; **không có epoch** như mạng nơ-ron. Tham số chi tiết và số vòng thực tế nằm trong `model_parameters.json`. Ba quy tắc R1–R3 của T20 đã tắt cho T60/T120.

Điểm ngoài mẫu thuộc quy trình train lại theo năm; không phải F1 đo bằng cách chạy file cuối lên chính dữ liệu đã train. Dữ liệu 2026 chỉ đánh giá được đến phiên có đủ H phiên giá tương lai, do đó khác số phiên giữa các kỳ hạn. Mean là trung bình F1 của năm năm; pooled là tính lại F1 trên toàn bộ dự đoán ghép lại, hai cách tính khác nhau.

Macro-F1 luôn tính trên đủ ba lớp `[bear, sideway, bull]`, với `zero_division=0`. Nếu một năm không có mẫu của một lớp, F1 lớp đó được tính 0; phân bố nhãn của từng năm được lưu trong `evaluation.json`. Vì nhãn dài hạn dễ chồng lấn và tập trung một lớp theo giai đoạn, cần đọc cùng điểm pooled, số mẫu và phân bố lớp.

Đây là đánh giá hồi cứu. Bộ đặc trưng D5/D6 đã được thiết kế trước trên lịch sử hiện có; không coi kết quả là một kiểm chứng tiến cứu hoàn toàn độc lập. Các nhãn kỳ hạn dài chồng lấn, khiến các mẫu phụ thuộc nhau. Kết quả trên giai đoạn mới vẫn cần theo dõi. Không cam kết các kỳ hạn đạt mức F1 của T20.

## 6. Đưa lên server

Chép toàn bộ thư mục này hoặc giải nén file ZIP cùng tên. Cài dependencies, chạy `verify_bundle.py`, tích hợp `Forecaster`, bổ sung pipeline tính features và lưu state riêng từng kỳ hạn. Không cần chép file joblib, dữ liệu lịch sử hay script train lên server chỉ để suy luận. Không nạp joblib từ nguồn không tin cậy.

`SHA256SUMS.txt` dùng phát hiện file bị thay đổi, không thay thế chữ ký xác thực nguồn phát hành. Các file mẫu là dữ liệu thử lịch sử, không phải khuyến nghị giao dịch.
