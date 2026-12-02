# Gói T20/T60/T120 — tổ hợp cố định sáu họ model

T20 được sao chép nguyên byte từ model ONNX cũ. Gói mới và các lần thử trước nằm ở thư mục riêng. Không train lại T20, không sửa trọng số hay quy tắc T20.

| Kỳ hạn mới | Mean Macro-F1 trước → sau | Pooled Macro-F1 trước → sau |
|---|---:|---:|
| T60 | 30,38% → 33,98% | 32,55% → 37,74% |
| T120 | 19,32% → 29,57% | 22,12% → 30,83% |

Kết quả cũ/mới của T60/T120 nằm trong `release.json`, chi tiết từng năm và phân bố lớp ở `models/T*/evaluation.json`. Đây là **kết quả phát triển hồi cứu**, không phải chứng cứ trên tập tương lai hoàn toàn chưa từng được xem. Quy tắc gộp cố định được thiết kế sau khi xem lần chọn tổ hợp v2 chưa tốt trên T60. Cần kiểm tra tiếp trên dữ liệu mới sau mốc 28/10/2026, khi đã có đủ H phiên để xác định nhãn.

## 1. T60/T120 mới hoạt động thế nào?

Mỗi kỳ hạn có 20 thành viên, chia thành sáu họ. Mỗi họ nhận trọng số 1/6; trong mỗi họ chia đều cho các thành viên:

| Họ | Số thành viên | Nội dung |
|---|---:|---|
| LightGBM phân loại | 10 | D0/D1, D2/D5 bỏ nhóm biến bao phủ, nhóm H; cân bằng/không cân bằng lớp; toàn lịch sử hoặc bốn năm gần đây |
| XGBoost phân loại | 4 | D0, D1, D5 ổn định, H |
| Random Forest | 1 | D0 |
| Logistic Regression | 2 | D0, H |
| Hồi quy lợi suất chuẩn hóa | 2 | Ridge và LightGBM hồi quy trên H; chuyển thành điểm ba lớp |
| KNN tương đồng lịch sử | 1 | Tìm 110 giai đoạn tương tự, gộp phân bố lợi suất |

Không dùng EMA, không điều chỉnh điểm lớp bằng các hệ số tìm trên validation, không áp R1–R3 của T20. Mục tiêu của cách gộp này là giảm phụ thuộc vào lựa chọn tổ hợp biến động giữa các giai đoạn. Nhiều model không bảo đảm tăng điểm: báo cáo giữ lại cả lần v2 không cải thiện.

Giữ nguyên nhãn T60/T120 của lần đầu. Trong đánh giá, các thành viên được fit lại mỗi 120 phiên trong năm, chỉ dùng mẫu có nhãn đã hoàn thành trước phiên bắt đầu khối. Những ứng viên nhóm H dùng thêm 24 đặc trưng giá quá khứ với cửa sổ 60/120/240 phiên. Các cột bao phủ dữ liệu và tỷ lệ tập con được bỏ trong nhóm stable; có nhánh nguyên bản trong thí nghiệm đối chứng, không tham gia tổ hợp này. Xem `feature_ablation.json` và `training_plan.json`.

## 2. Cài và chạy

Đã kiểm tra bằng Python 3.10; suy luận chỉ cần NumPy và ONNX Runtime.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python verify_bundle.py
python inference.py --horizon 60 --input examples/T60_single.json --state state/T60.json
```

Có ba graph riêng: `models/T20/model.onnx`, `models/T60/model.onnx`, `models/T120/model.onnx`. Đổi kỳ hạn thì phải gọi đúng graph, không chỉ đổi sigma trên cùng một model.

Ứng dụng có thể gọi:

```python
from inference import Forecaster
model = Forecaster(60)  # Khởi tạo một lần.
result, next_state = model.predict(payload, state=previous_state)
```

Gói không tự thu thập dữ liệu hay mở API/server; đây là hàm và CLI để tích hợp vào ứng dụng hiện có.

## 3. Đầu vào mới và cách tính thêm cột

T20 giữ hợp đồng cũ 267 cột. T60/T120 trong gói này dùng **260 cột**, lấy đúng tên và thứ tự từ `models/T*/contract.json → inputs.features.order`. Nhánh H thêm 24 cột `long_*`; một số cột gốc không còn cần cho các nhánh đã chọn. Không truyền mặc định toàn bộ 267 cột cũ vào graph mới.

`extra_features.py` tính 24 cột bổ sung bằng Python chuẩn, không cần pandas. Đưa ít nhất 241 giá Close liên tiếp theo lịch giao dịch, từ cũ đến mới, kết thúc đúng phiên dự đoán:

```python
from extra_features import compute_extra_features
merged = dict(original_features)  # Các đặc trưng gốc đã tính đúng pipeline.
merged.update(compute_extra_features(close_history))
features = {name: merged[name] for name in model.columns}
```

Hàm không chứa bất cứ giá tương lai nào. T60 và T120 dùng cùng 24 cột quá khứ này; nhãn và các bộ học của hai kỳ hạn khác nhau. Cần 241 Close vì lợi suất 240 phiên phải biết giá ở cả hai đầu.

Với mỗi n = 60, 120, 240, các biến là: log(Close hiện tại / Close cách n phiên), độ lệch chuẩn mẫu của n lợi suất ngày, Close/MA_n−1, Close/max_n−1, tỷ lệ phiên tăng trong n lợi suất, căn trung bình bình phương phần lợi suất âm, lợi suất n phiên chia (vol_n×sqrt(n)), và vol_20/vol_n. Tỷ số có mẫu số bằng 0 trả `None`. Hàm đã được đối chiếu với pipeline pandas lúc train.

Các cột gốc vẫn phải tính như repository, bao gồm căn thời điểm tin tức và dữ liệu quốc tế. Gói không biến OHLCV đơn thuần thành toàn bộ bộ đặc trưng thị trường. Giá trị thiếu dùng `null`, không tự thay bằng 0; mọi khóa vẫn phải hiện diện. Runtime từ chối thiếu/thừa cột, vô cực, tất cả cột trống và sigma không dương.

Payload gồm:

```json
{
  "date": "2026-10-26",
  "previous_trading_date": "2026-10-23",
  "horizon_sigma": 0.08,
  "features": {"cac_khoa_day_du_theo_contract": 1.23}
}
```

Đây chỉ là minh họa cấu trúc; xem `examples/` để có request đầy đủ, không dùng nguyên đoạn minh họa để chạy. `previous_trading_date` lấy từ lịch giao dịch thực, không lấy ngày lịch hôm trước.

## 4. Sigma, nhãn và kết quả

`sigma_H = std(20 lợi suất log ngày gần nhất, ddof=1) × sqrt(H)`. Mỗi lợi suất ngày = ln(Close phiên hiện tại / Close phiên trước). Cần 21 Close cho 20 lợi suất. H là số phiên giao dịch 20/60/120, gần tương ứng 1/3/6 tháng, không phải ngày lịch. Truyền sigma dạng thập phân, không nhân 100.

Nhãn train dùng lợi suất tương lai `R_H = ln(Close[t+H]/Close[t])`:

| prediction | signal | Điều kiện tạo nhãn |
|---|---|---|
| 0 = giảm | -1 | R_H < -sigma_H |
| 1 = đi ngang | 0 | -sigma_H ≤ R_H ≤ sigma_H |
| 2 = tăng | +1 | R_H > sigma_H |

Giá tương lai chỉ dùng tạo nhãn train/đánh giá. Không đưa lợi suất tương lai, nhãn hoặc ngày kết thúc nhãn vào features. Cách nhân sqrt(H) là quy ước đặt ngưỡng theo biến động, không bảo đảm biến động tương lai đúng bằng ngưỡng đó.

`class_scores` có tổng 1 nhưng chưa được hiệu chỉnh thành tỷ lệ dự đoán đúng thực nghiệm. Đây là phân loại xu hướng theo ngưỡng biến động, không dự đoán mức giá cụ thể.

Giữ state riêng theo kỳ hạn và checksum. T20 vẫn có EMA; hai graph mới không làm mượt nhưng runtime giữ cùng giao diện và tính idempotent. Cùng phiên/cùng dữ liệu trả lại kết quả cũ, không cập nhật lần thứ hai. State sai model/kỳ hạn, ngày lùi hay cùng phiên nhưng thay dữ liệu sẽ bị từ chối. Khi đổi file model phải tạo state mới; ứng dụng nhiều worker phải tuần tự hóa việc lưu state.

## 5. Giới hạn của điểm đánh giá

Mean là trung bình Macro-F1 năm 2022–2026, pooled là tính F1 trên toàn bộ dự đoán ghép. Macro-F1 luôn tính đủ ba lớp, `zero_division=0`; nhãn dài hạn chồng lấn nên số phiên không phải số quan sát độc lập.

Điểm báo cáo thuộc quy trình fit lại native theo thời gian. File ONNX cuối được fit trên dữ liệu đã đủ nhãn đến 28/10/2026, rồi đối chiếu Python trên 250 phiên liên tiếp. Kiểm tra xuất đúng phép tính không phải một phép đo F1 ngoài mẫu mới của bản fit cuối.

T20 vẫn giữ nguyên file, nhưng điểm Mean 60,33% / pooled 64,68% là benchmark lịch sử khác recipe với graph ONNX T20 hiện có. Lần này không xác nhận lại các điểm đó cho graph T20, không giới thiệu cả ba file là “F1 6x”.

`models/T*/model_parameters.json` ghi tham số và số vòng/cây thực tế. LightGBM/XGBoost 160 vòng, RF 180 cây, Logistic Regression ghi số vòng solver; không gọi chúng là epoch. `training_verification.json` ghi kiểm tra nhãn/thời gian/điểm; `SHA256SUMS.txt` kiểm tra toàn vẹn file.
