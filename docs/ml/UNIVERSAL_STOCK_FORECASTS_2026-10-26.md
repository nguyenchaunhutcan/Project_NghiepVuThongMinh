# Mở dự báo từng mã ngoài danh sách train — 26/10/2026

## Kết quả và phạm vi

Ba model Pro Logistic, CatBoost, RBF xấp xỉ dùng chung cho các mã có lịch sử phù hợp. Không còn whitelist 30 mã hoặc snapshot đầu vào cố định trong service Pro. Giao diện có ô “Nhập mã khác (kể cả ngoài VN100)”; có thể giữ mã đang chọn hoặc nhập mã khác. VN30/VN100 và chart hiện có được giữ.

Mọi mã cổ phiếu hợp lệ theo định dạng đều có thể gửi yêu cầu; khả năng trả dự báo phụ thuộc nguồn DNSE có dữ liệu và vượt kiểm tra chất lượng, không đồng nghĩa mọi mã niêm yết đều được nguồn hỗ trợ. Mã ngoài 100 mã train được ghi `UNSEEN_SYMBOL`, kèm thông báo chất lượng riêng mã chưa xác nhận. Mã thuộc train ghi `TRAINING_UNIVERSE`, không gắn nhãn đã kiểm định riêng mã. Không tạo kết quả cho mã không tồn tại, thiếu phiên, dữ liệu cũ hoặc bất thường.

## Huấn luyện và kiểm định

Dùng chính archive VN100 của dự án: 230.256 hàng có nhãn trưởng thành, đặc trưng từ 05/04/2006; nhãn T+20 chỉ dùng khi toàn bộ 21 phiên đường đi hợp lệ. Bản refit cuối dùng 100 mã, nhãn trưởng thành đến 26/10/2026. Đây là ba model dùng chung; không train riêng theo mã, không train lại khi người dùng bấm dự báo.

Giữ riêng 20 mã theo hash cố định, hoàn toàn vắng khỏi fit kiểm định. Fit trước 2023 chỉ dùng nhãn kết thúc trước 2023 và thực tế có 75 mã: trong 80 mã ứng viên còn năm mã không có lịch sử đủ sớm. Nhóm `training_pool` vì vậy không có nghĩa tất cả đã xuất hiện trong fit. Test từ 2023 đến nhãn trưởng thành mới nhất. Cấu hình ba model khóa trước kiểm định, không chọn theo kết quả test. Scaler/Nyström chỉ fit trên train. Model cuối refit trên toàn bộ dữ liệu đủ điều kiện; metrics kiểm định thuộc các fit riêng đóng băng trước 2023.

| Model | Accuracy 20 mã giữ riêng, nguồn chính | AUC | Accuracy đối chiếu DNSE, 20 mã giữ riêng | AUC DNSE |
|---|---:|---:|---:|---:|
| logistic | 54.78% | 0.565 | 51.29% | 0.511 |
| catboost | 54.66% | 0.574 | 55.49% | 0.560 |
| rbf | 57.19% | 0.593 | 54.88% | 0.566 |

Nguồn chính lịch sử dài là nmquan; dữ liệu chạy dự báo là DNSE, tách chuỗi, không trộn giá. Việc đổi nguồn làm thay đổi chất lượng, đặc biệt Logistic; giao diện có số đối chiếu DNSE trong chi tiết kiểm định. Các con số không phải forward test hay đảm bảo accuracy cho mã khác. Vẫn có survivorship bias từ rổ VN100 hiện tại, quy ước điều chỉnh chưa được xác nhận, nhãn chồng lấn và tương quan giữa mã. Không tuyên bố tốt hơn model cũ vì protocol khác nhau.

`ml/train_universal_stock_forecasts.py` có tham số --data, --output, --bundle; đầu ra thí nghiệm không được ghi đè. `ml/reports/universal_stock_20261026/{protocol,evaluation,summary}.json` lưu cấu hình, số liệu từng nhóm/từng mã và receipt. `source_data` giữ bản sao khoảng 9 MB các CSV gzip/audit/manifest phục vụ tái lập, tách khỏi archive cập nhật hằng ngày. ONNX mới nằm trong `stock-forecast-universal`; các bundle legacy được giữ nguyên để rollback. RBF là StandardScaler + Nyström 128 landmarks + LogisticRegression, không phải SVM kernel chính xác.

## Cách code hoạt động

1. `ProStockForecastService` giữ endpoint/quyền Pro cũ, nạp ba ONNX có SHA-256 và kiểm tra hợp đồng 32 đặc trưng. ONNX chỉ dùng một thread/model. Cache tối đa 512 kết quả trong 15 phút theo model/version/mã/ngày và vector đặc trưng; dữ liệu đổi không nhận kết quả cũ cùng ngày.
2. `StockForecastData` lấy lịch sử DNSE theo nhu cầu, cùng VNINDEX/VN30; cache 128 chuỗi trong 15 phút, cache mã không tồn tại 5 phút. Một luồng lấy dữ liệu tại một thời điểm gộp ba yêu cầu model và hạn chế tải nguồn. Chỉ HTTPS đến host cố định; timeout kết nối/request, tối đa 2 MB đọc, kiểm tra số/biên OHLCV/độ dài/duplicate. Lỗi nguồn đi qua circuit breaker riêng; lỗi thiếu dữ liệu không mở breaker model.
3. V20 thêm `stock_forecast_bars` và `stock_forecast_fetch_state`; upsert theo mã/ngày, giới hạn cửa sổ 800 ngày. Đây là bảng quan sát độc lập, không thêm assets/giao dịch/tiền mặt. VNDIRECT VND không đọc hoặc ghi đè VND tiền mặt. Lịch sử VN100/index được seed từ archive DNSE đã kiểm checksum.
4. `UniversalStockFeatures` đối chiếu Python: giữ lịch VNINDEX, không nén phiên hoặc điền giá trống. Cần 61 phiên liên tiếp hợp lệ; volume dương, giá hữu hạn/dương, không có bước nhảy trên 20%. Các đặc trưng 120/200/250 dùng 0 + cờ sẵn có khi chưa đủ cửa sổ; không giả giá. Ngày hiện tại chỉ được dùng sau 15:30 giờ VN, dữ liệu quá bảy ngày bị từ chối.
5. `ml/seed_stock_forecast_data.py` dùng stdlib và khóa archive, kiểm SHA DNSE trước khi import; chạy sau collector qua ExecStartPost của service đồng bộ ngày. Các mã ngoài VN100 tự làm mới khi có người yêu cầu. Không tải toàn bộ thị trường vào đĩa ngay từ đầu.

Thiếu dữ liệu trả 422 có lý do; mã/model không hợp lệ trả 400/404; gián đoạn inference/nguồn trả 503 với Retry-After. Không hứa dự báo cho mã quá mới. Chưa thêm model riêng cho dưới 61 phiên vì chưa có kiểm định đủ cơ sở.

## Kiểm tra và triển khai

- Backend: 20 tests pass, gồm parity ONNX/Python ba model, parity 32 đặc trưng với lịch sử thật và lịch sử ngắn, gap/zero-volume/jump/stale, quyền Free/Pro, CSRF/idempotency gói giả lập, circuit breaker và routes VN30/VN100/chart.
- Python: 4 kiểm tra artifact/protocol/receipt/checksum/đối chiếu nguồn pass. Frontend production build, 19 UI tests và 5 security tests pass.
- Bản thử thật: 100 mã × 3 model = 300 yêu cầu, tất cả 200; fingerprint toàn bộ 539 transactions trước/sau không đổi. Browser dùng session test ngắn hạn, kiểm FPT/DBC/VND và QNS ngoài VN100, nhãn nguồn/phạm vi, mã không tồn tại 422, anonymous 401, mobile không tràn ngang. Không tạo checkout hay đơn/giao dịch tiền thật.
- GitNexus: service forecast LOW (1 caller/1 process/1 module), UI LOW (1 caller/2 processes/2 modules); hàm Python dùng chung CRITICAL đã được thông báo và giữ nguyên. Các lifecycle/tests có cạnh đồ thị thiếu được kiểm tra bằng routes/tests thực tế.

Backup và cấu hình runtime riêng: `~/.local/state/equifolio-universal-rollout` (quyền hạn chế), dump trước V20. Image mới `equifolio-universal-{backend,frontend}:20261026`; rollback `equifolio-universal-*-before:20261026`. V20 chỉ bổ sung bảng nên có thể rollback ứng dụng mà giữ DB; không restore đè giao dịch mới. Giữ nguyên ADMIN_FORECAST_USER_ID và BILLING_DEMO_ENABLED=true. Luồng nâng cấp/gia hạn vẫn chỉ giả lập.

Xác nhận bản đang chạy: V20 áp dụng thành công; ba model sẵn sàng; 300/300 yêu cầu trên VN100 thành công, QNS ngoài VN100 thành công, mã không tồn tại 422 và anonymous 401. Browser desktop/mobile pass sau khi chờ biểu đồ hoàn tất resize. Fingerprint transactions trước/sau kiểm tra không đổi. Đã dọn container/DB preview, dependency cache và target cũ của bản build tạm; còn khoảng 600 MB trống. Timer vẫn active, ExecStartPost đã cài.

Job thực tế sau triển khai đã chạy hết cả collector và ExecStartPost: Result=success, ExecMainStatus=0; không còn việc chờ kiểm tra lịch đồng bộ. Giá VND tiền mặt vẫn 1, chuỗi VNDIRECT riêng biệt. Bản sao dữ liệu train đã kiểm lại SHA của ba file/chuỗi cho đủ 102 chuỗi.
