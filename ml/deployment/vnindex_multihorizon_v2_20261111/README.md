# Gói đa kỳ hạn v2 — giữ nguyên T20, thử cải thiện T60/T120

**Đây là gói lưu thí nghiệm chọn tổ hợp, không phải bản cải thiện được chọn.** T60 của cách chọn này giảm điểm. Bản được giữ để tích hợp thử là thư mục `vnindex_multihorizon_robust_20261111` với cách gộp cố định sáu họ model; xem báo cáo `ml/reports/long_horizon_robust_20261111/REPORT.md`.

Gói này nằm riêng với `vnindex_multihorizon_20261111`. Model T20 được sao chép nguyên byte từ bản cũ, có kiểm tra SHA-256. Không train lại T20, không sửa các quy tắc hay trọng số T20. `release.json` ghi kết quả của T60/T120 mới và kết quả lần trước.

## Cách train mới học gì từ bản cũ?

- Cho các họ model khác nhau cạnh tranh: LightGBM, XGBoost, Random Forest, Logistic Regression, hồi quy lợi suất chuẩn hóa và KNN. Không tính các seed giống nhau thành nguồn thông tin mới.
- Có ứng viên học toàn bộ lịch sử trưởng thành và ứng viên chỉ dùng bốn năm gần đây, như cách học theo cửa sổ của các script cũ.
- Cập nhật các bộ học sau mỗi 120 phiên trong năm; mỗi lần cập nhật chỉ dùng các nhãn đã hoàn thành trước phiên đó. Khoảng chờ nhãn là H=60 hoặc H=120.
- Chọn nhánh và trọng số bằng dự đoán ngoài mẫu của ba năm trước, chỉ lấy những nhãn đã biết trước năm đang đánh giá. Có thể chọn một model đơn nếu tổ hợp không cải thiện validation.
- Tổ hợp tối đa ba bước bổ sung từ tám ứng viên đứng đầu validation. Trọng số không âm, tổng bằng 1. Độ làm mượt và hệ số ba lớp cũng được chọn trên validation.
- Giữ nguyên định nghĩa nhãn của lần trước để so sánh; không thay nhãn theo điểm test. Không sao chép ba quy tắc R1–R3 của T20 sang kỳ hạn khác.

Những thay đổi được thiết kế sau khi đã xem kết quả yếu của lần đầu. Vì thế đây là **phát triển hồi cứu trên lịch sử đã được xem**, không phải kết quả của một tập test tương lai hoàn toàn độc lập. Dù chọn cấu hình theo thời gian, vẫn cần kiểm chứng trên dữ liệu mới sau mốc hiện có. Không lấy điểm mới để khẳng định chắc chắn đạt mức benchmark T20 lịch sử.

## Vì sao có nhóm đặc trưng ổn định?

Phân tích nhánh D2 T120/2024 cũ cho thấy `stocks_index_cap_coverage_lag1` đóng góp rất mạnh vào dự đoán giảm. Mức bao phủ, số mã quan sát và tỷ lệ tập con có thể thay đổi theo dữ liệu thu thập. Vì vậy có các ứng viên bỏ bảy biến đó trong D2/D5, đồng thời giữ D2 nguyên bản làm đối chứng. Đây là giả thuyết được kiểm tra bằng `feature_ablation.json`, không mặc định biến bao phủ là nguyên nhân duy nhất.

Nhóm H bổ sung 24 biến quá khứ từ giá đóng cửa: tại cửa sổ 60, 120, 240 phiên, tính lợi suất log, độ lệch chuẩn ngày, khoảng cách đến MA, drawdown, tỷ lệ phiên tăng, biến động giảm, xu hướng chuẩn hóa và tỷ lệ biến động ngắn/dài. Chỉ các nhánh dùng nhóm H mới cần các cột này. Công thức và danh sách đầy đủ ở `training_plan.json`, code ở `ml/train_vnindex_long_horizons_v2.py → prepare()`.

## Chạy trên server

Đã kiểm tra với Python 3.10; suy luận chỉ cần NumPy và ONNX Runtime, không cần thư viện train.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python verify_bundle.py
python inference.py --horizon 60 --input examples/T60_single.json --state state/T60.json
```

`models/T20`, `models/T60`, `models/T120` là ba graph riêng. **Số cột của T60/T120 v2 phụ thuộc các nhánh được chọn, không mặc định 267.** Dùng đúng tên/thứ tự trong `models/T*/contract.json → inputs.features.order`. Không truyền toàn bộ bộ cột khác hợp đồng. JSON mẫu đầy đủ nằm ở `examples/`; giá trị thiếu dùng `null`, không tự thay bằng 0.

Hàm gọi:

```python
from inference import Forecaster
model = Forecaster(120)
result, next_state = model.predict(payload, state=previous_state)
```

Khởi tạo một instance cho mỗi kỳ hạn. Payload gồm `date`, `previous_trading_date`, `horizon_sigma`, `features`. Ngày dự đoán là sau khi thị trường phiên t đóng cửa. Dữ liệu quốc tế, tin tức và dữ liệu công bố phải được căn theo thời điểm thực sự biết, như pipeline gốc. Model không tự thu thập dữ liệu hay đọc trực tiếp bài báo.

`horizon_sigma = std(20 lợi suất log ngày gần nhất, ddof=1) × sqrt(H)`. Cần 21 mức Close để có 20 lợi suất ngày. Dùng số thập phân, không nhân 100. H là 20/60/120 phiên giao dịch. Cách tỷ lệ căn bậc hai là quy ước đặt nhãn dựa trên biến động quá khứ, không bảo đảm biến động tương lai đúng bằng ngưỡng này.

Những đặc trưng `long_*` phải tính bằng quá khứ theo đúng script trước khi gửi vào model. Gói không chứa dịch vụ tự cập nhật 267 đặc trưng gốc. Việc chuẩn bị đầu vào đầy đủ vẫn cần pipeline dữ liệu của repository.

## Nhãn và trạng thái

Lợi suất để tạo nhãn train là `ln(Close[t+H]/Close[t])`:

| `prediction` | `signal` | Nhãn |
|---|---|---|
| 0 | -1 | Giảm: lợi suất < -sigma_H |
| 1 | 0 | Đi ngang: trong [-sigma_H, +sigma_H] |
| 2 | +1 | Tăng: lợi suất > +sigma_H |

`class_scores` là ba điểm chuẩn hóa, chưa được hiệu chỉnh thành xác suất đúng thực nghiệm. Không dùng giá tương lai để tính đầu vào. Giá tương lai chỉ được dùng để tạo nhãn train/đánh giá.

Lưu state EMA riêng theo kỳ hạn và checksum model. Không dùng state T20 cho T60. `previous_trading_date` phải lấy từ lịch giao dịch thực. Cùng phiên và dữ liệu không đổi sẽ trả kết quả đã lưu; request lùi ngày hay state sai model sẽ bị từ chối. Ứng dụng nhiều worker phải tuần tự hóa việc cập nhật state theo từng model.

Khi đổi file model cần khởi tạo state mới hoặc phát lại lịch sử bằng phiên bản mới. Backtest v2 mang điểm EMA qua các lần cập nhật bộ học trong cùng năm và reset ở đầu năm; vì vậy không coi cách cold-start sau mỗi lần thay file trên server là hoàn toàn giống backtest. Nếu cấu hình cuối không dùng EMA thì điểm này không ảnh hưởng.

## Đọc đúng kết quả

`models/T60/evaluation.json`, `models/T120/evaluation.json` ghi Mean Macro-F1 theo năm, pooled, baseline, điểm phiên bản trước và cấu hình từng năm. Hai bản dùng đúng ngày test và nhãn của lần trước. Macro-F1 luôn tính đủ ba lớp, `zero_division=0`; mẫu kỳ hạn dài chồng lấn và không độc lập.

Điểm ngoài mẫu là điểm của quy trình refit theo thời gian bằng các bộ học native. File ONNX cuối được train lại trên dữ liệu đã đủ nhãn đến 28/10/2026, rồi kiểm tra khớp Python trên 250 phiên liên tiếp. Kiểm tra export không phải một phép đo F1 ngoài mẫu mới của file fit cuối.

**T20:** các số Mean 60,33% / pooled 64,68% là benchmark lịch sử khác recipe với ONNX T20 hiện có. Graph T20 vẫn nguyên vẹn, chưa tái đánh giá ngoài mẫu đúng graph đó trong lần này.

`SHA256SUMS.txt` kiểm tra toàn vẹn file. Gói cung cấp runtime/CLI để tích hợp vào ứng dụng hiện có; không tự mở cổng, chạy dịch vụ thu thập hay đẩy lên server.
