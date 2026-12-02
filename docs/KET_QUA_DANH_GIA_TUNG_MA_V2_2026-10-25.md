# Kết quả train model đánh giá từng mã V2 — 25/10/2026

## Kết luận

Đã train và so **15 cấu hình**, gồm 5 biến thể thuật toán × 3 cửa sổ lịch sử. CatBoost depth 4 dùng 5 năm được chọn **chỉ từ validation 2019–2022**, trước khi chạy test 2023–2026.

**Bản được chọn chưa đạt chất lượng để thay model đang chạy.** Trên 22,481 mẫu test, accuracy chỉ 48.55%, balanced accuracy 49.82%, AUC 0.524. Cách luôn đoán tăng đạt 51.59%. Model mới vẫn thiên giảm: chỉ 9.90% dự báo là tăng trong khi thực tế 51.59% mẫu tăng.

Model thị trường và model admin đang dùng được giữ nguyên. File ONNX mới chỉ nằm trong thư mục nghiên cứu, `production_eligible=false`; không được chép vào backend hay đưa lên web.

## Dữ liệu nào đã được train?

Nguồn: `ml/data/research/vn30_2006_20261023/`, SHA-256 manifest `d1ae7b4bd00128be73ac5e44f2e9790db79a647449fccad88df4305b1e16863f`.

- Gồm lịch sử của **30 cổ phiếu trong rổ VN30 hiện hành**, nguồn mở từ 2006 tới 23/10/2026; mỗi mã dùng từ phiên có dữ liệu thực.
- **VNINDEX và VN30 chỉ là đặc trưng bối cảnh**, không phải cổ phiếu/mẫu mục tiêu để xếp hạng hay đánh giá.
- Sau lọc có **68,492 mẫu có nhãn**, 4,654 ngày, đủ 30 mã. Ngày đặc trưng đầu 2006-04-20, ngày cuối có đủ nhãn 2026-09-25. Tháng gần cuối không có nhãn 20 phiên hoàn chỉnh thì không được dùng làm nhãn train/test.
- Phần 2006–2011 không có VN30 dùng cờ “VN30 chưa có”, không tự chế giá VN30. Đặc trưng dài 120/200/250 phiên chưa đủ dùng giá trị thiếu trung tính kèm cờ hiện diện; **không tạo giá/phiên giả**. Tối thiểu cần 61 phiên quá khứ hợp lệ để mã mới vẫn được đánh giá.
- Tập này là các mã đang ở rổ hiện nay, không phải danh sách thành viên VN30 theo từng ngày lịch sử. Thiên lệch sống sót/thành viên vẫn tồn tại. VPL chỉ có đợt niêm yết 2025, chưa có đoạn cũ 2008–2011.

### Xử lý chênh lệch nguồn trước khi fit

Không lấy trung bình hay ghép hai chuỗi giá. Dùng nguyên chuỗi nguồn chính, kiểm tra lợi suất ngày với DNSE trên cặp ngày có cùng phiên trước đó. Giá tuyệt đối lệch do hệ số điều chỉnh có thể không làm đổi lợi suất; vì vậy không tự kết luận mọi dòng lệch giá là sai.

Đánh dấu ngày có lợi suất hai nguồn lệch **trên 0,5 điểm phần trăm**, bước nhảy giá trên 20%, giá/khối lượng không hợp lệ hoặc không giao dịch. Có **1,763 sự kiện ngày–mã/chỉ số bị đánh dấu**. Loại mẫu nếu cửa sổ ngắn quá khứ hoặc đường đi của nhãn tương lai chạm ngày bị đánh dấu. Các đặc trưng dài không đủ cửa sổ sạch có cờ thiếu riêng.

Đây là **lọc bảo thủ cho nghiên cứu**, không phải xác nhận đã giải quyết căn nguyên corporate action. Chỗ chỉ có một nguồn, đặc biệt lịch sử sớm, vẫn chưa được chứng thực độc lập. Mô hình không tự sửa hay ghi đè CSV gốc. Chi tiết ở `quarantined_sessions.csv` và `data_audit.json`.

## Mục tiêu, chia tập và chống lấy điểm nhờ “trung tính”

Nhãn là **giá đóng cửa sau 20 phiên cao hơn hôm nay hay không**. Bằng giá được xếp lớp không tăng. Không dự báo giá đích, không trừ phí/thuế, không coi kết quả này là chiến lược có lãi.

- Validation 1: train trước 2019, kiểm tra 2019–2020.
- Validation 2: train trước 2021, kiểm tra 2021–2022; được phép học dữ liệu của các năm đã qua.
- Chọn cấu hình bằng trung bình balanced accuracy của hai validation, rồi AUC/Brier nếu cần phân hạng.
- Test cuối: train bằng các nhãn kết thúc trước 01/01/2023, đánh giá các ngày từ 2023 trở đi. Sau lọc dữ liệu, khoảng test thực tế là **2023-02-01 – 2026-09-25**.
- Các mẫu có nhãn tương lai vượt ranh giới bị loại; không chia ngẫu nhiên.

Mọi mẫu test đều phải được phân tăng/không tăng ở ngưỡng **0,5**. Điểm 45–55 chỉ được thống kê riêng là “chưa rõ”; **không xóa các mẫu đó để nâng accuracy**.

Model của bài test giữ trọng số cố định từ trước 2023 trong suốt giai đoạn test. Đây là kiểm tra tổng quát hóa theo thời gian dài, chưa phải mô phỏng tái huấn luyện định kỳ. Những năm này từng được xem trong các nghiên cứu trước: gọi đây là kiểm định lịch sử, không phải forward test mù độc lập.

## Các thuật toán đã so

1. Logistic Regression 8 đặc trưng theo cách cũ, làm đối chứng thuật toán.
2. Logistic Regression 32 đặc trưng, có trọng số cân bằng hai lớp.
3. LightGBM 7 lá.
4. LightGBM 15 lá.
5. CatBoost depth 4.

Mỗi loại chạy với toàn bộ lịch sử có thể dùng, 10 năm hoặc 5 năm trước ranh giới train. Tất cả dùng cùng quy tắc lọc và purge; mỗi ngày có tổng trọng số train như nhau. Không tạo 30 model riêng và không dùng mã chứng khoán làm nhãn mục tiêu.

Protocol và cấu hình được lưu **trước fit** trong `protocol.json`, kèm hash file train. Các ngưỡng quality gate cũng có trong file train đã hash lúc đăng ký. Không chọn lại model theo điểm test dù cấu hình khác có điểm test cao hơn.

## So các cửa sổ lịch sử trên cùng tập test

Mỗi cửa sổ dùng cấu hình thắng validation của chính nó; đây là so cả cửa sổ + thuật toán chọn được, không phải thí nghiệm chỉ thay số năm của một thuật toán cố định.

| Lịch sử | Cấu hình chọn từ validation | Accuracy test | Balanced accuracy | AUC |
|---|---|---:|---:|---:|
| Toàn bộ | old_logistic_all | 49.80% | 51.10% | 0.496 |
| 10 năm | lgbm15_10y | 50.34% | 51.04% | 0.534 |
| 5 năm | catboost4_5y | 48.55% | 49.82% | 0.524 |

## Kết quả chung và các đối chứng

| Bản đánh giá | Accuracy | Balanced accuracy | AUC | Brier ↓ |
|---|---:|---:|---:|---:|
| CatBoost đã hiệu chuẩn | 48.55% | 49.82% | 0.524 | 0.2524 |
| CatBoost trước hiệu chuẩn | 49.62% | 50.36% | 0.524 | 0.2599 |
| Thuật toán Logistic 8 đặc trưng, train lại trên lịch sử dài | 51.24% | 51.42% | 0.504 | 0.2518 |
| Luôn đoán tăng | 51.59% | 50.00% | 0.500 | 0.4832 |
| Luôn đoán không tăng | 48.41% | 50.00% | 0.500 | 0.5148 |
| Đoán theo lớp phổ biến của từng mã trong train | 50.32% | 50.58% | 0.496 | 0.2544 |
| Đoán theo đà giá 20 phiên | 49.72% | 49.60% | 0.496 | 0.5028 |

Đối chứng Logistic được **train lại theo cùng ranh giới thời gian**, không lấy model production đã học dữ liệu mới hơn để chấm ngược lịch sử. Brier của các dự đoán cứng luôn tăng/giảm và momentum rất bất lợi vì chúng gán điểm gần 0/1; dùng accuracy làm đối chứng chiều, không suy diễn đó là phép hiệu chuẩn xác suất tốt.

### Các metric nghĩa là gì?

- **Accuracy:** phần trăm mẫu đoán đúng; có thể trông cao khi chỉ đoán lớp phổ biến.
- **Balanced accuracy:** trung bình tỷ lệ nhận ra đúng hai chiều. Khoảng 50% là mức không có lợi thế rõ trong bài toán nhị phân.
- **AUC:** khả năng xếp mẫu tăng cao điểm hơn mẫu không tăng, không phụ thuộc riêng ngưỡng 0,5. 0,5 gần ngẫu nhiên; AUC hơi cao hơn 0,5 chưa đủ làm hệ thống hữu ích.
- **Brier:** trung bình bình phương sai số của đầu ra 0–1; càng nhỏ càng tốt. Phải so với điểm cố định theo tỷ lệ lớp trong train.
- **Recall tăng:** trong các mẫu thực sự tăng, model nhận ra được bao nhiêu. Bản chọn chỉ đạt **9.73%**.
- **Recall không tăng:** trong các mẫu không tăng, model nhận ra bao nhiêu. Bản chọn đạt **89.92%**.
- **Macro F1:** trung bình F1 của hai lớp, buộc nhìn cả hai chiều; bản chọn đạt **0.396**.
- **Tỷ lệ “chưa rõ”:** số điểm nằm trong 45–55; chỉ là thống kê giao diện. Bản chọn có **66.22%**, nhưng toàn bộ các mẫu đó vẫn nằm trong accuracy ở trên.

### Ma trận nhầm lẫn

| Thực tế \ Dự đoán | Không tăng | Tăng |
|---|---:|---:|
| Không tăng | 9,787 | 1,097 |
| Tăng | 10,469 | 1,128 |

Model không được lấy điểm bằng cách né sang lớp trung tính; kết quả này cho thấy **lệch sang không tăng**, bỏ lỡ nhiều trường hợp tăng.

### Hiệu chuẩn đã làm gì?

Platt calibration được fit trên dự đoán validation ngoài mẫu 2019–2022, không dùng nhãn test. Trên test, hiệu chuẩn lại làm accuracy giảm từ **49.62% xuống 48.55%**, tỷ lệ dự đoán tăng giảm từ **26.81% xuống 9.90%**. Nó cải thiện Brier của chính CatBoost nhưng vẫn thua điểm cố định của đối chứng.

Điều này cho thấy phép hiệu chuẩn từ giai đoạn cũ không ổn định trên giai đoạn mới. Không sửa ngưỡng theo test để tô đẹp kết quả, cũng không ép model phát tín hiệu tự tin hơn chỉ để giảm chữ “chưa rõ”.

## Theo từng năm

| Năm | Mẫu test | Accuracy | Balanced accuracy | AUC | Tỷ lệ dự đoán tăng |
|---|---:|---:|---:|---:|---:|
| 2023 | 3,215 | 49.74% | 46.83% | 0.469 | 14.18% |
| 2024 | 6,983 | 49.45% | 50.68% | 0.521 | 11.71% |
| 2025 | 6,976 | 39.82% | 48.71% | 0.594 | 8.64% |
| 2026 | 5,307 | 58.13% | 51.92% | 0.500 | 6.56% |

## Theo từng mã

Đều là đầu ra của **cùng một model chung**. Accuracy cao ở một mã có thể do mã đó thường đi theo một chiều; phải đọc balanced accuracy và số mẫu cùng lúc. Mã mới có ít lịch sử không đủ để kết luận độ tin cậy.

| Mã | Mẫu test | Accuracy | Balanced accuracy | AUC | Dự đoán tăng | Chưa rõ 45–55 |
|---|---:|---:|---:|---:|---:|---:|
| ACB | 726 | 45.73% | 49.12% | 0.575 | 8.95% | 66.94% |
| BID | 797 | 48.56% | 50.95% | 0.582 | 7.65% | 71.27% |
| BSR | 701 | 44.65% | 48.11% | 0.500 | 10.13% | 59.77% |
| CTG | 791 | 46.27% | 50.69% | 0.522 | 11.63% | 68.90% |
| FPT | 796 | 49.87% | 49.95% | 0.532 | 20.10% | 83.79% |
| GAS | 806 | 57.94% | 52.99% | 0.583 | 5.33% | 55.96% |
| GVR | 792 | 46.72% | 49.10% | 0.524 | 13.64% | 64.90% |
| HDB | 800 | 35.75% | 44.68% | 0.426 | 11.50% | 75.12% |
| HPG | 796 | 50.63% | 50.95% | 0.537 | 7.04% | 66.21% |
| LPB | 792 | 43.06% | 50.64% | 0.549 | 16.41% | 67.17% |
| MBB | 810 | 40.37% | 47.84% | 0.527 | 9.26% | 72.96% |
| MCH | 703 | 46.94% | 53.19% | 0.563 | 20.34% | 72.55% |
| MSN | 790 | 53.16% | 49.07% | 0.493 | 5.19% | 69.62% |
| MWG | 790 | 37.34% | 42.56% | 0.401 | 12.78% | 72.78% |
| SAB | 790 | 56.20% | 51.14% | 0.563 | 7.34% | 65.70% |
| SHB | 788 | 57.36% | 50.69% | 0.559 | 6.09% | 66.75% |
| SSB | 794 | 62.47% | 56.08% | 0.643 | 12.72% | 57.56% |
| SSI | 795 | 45.53% | 47.34% | 0.513 | 8.81% | 71.19% |
| STB | 789 | 39.04% | 48.99% | 0.584 | 12.17% | 68.57% |
| TCB | 803 | 39.98% | 48.42% | 0.501 | 10.46% | 74.72% |
| TCX | 171 | 68.42% | 51.33% | 0.640 | 5.85% | 53.22% |
| VCB | 789 | 53.49% | 49.52% | 0.489 | 8.37% | 64.77% |
| VHM | 795 | 46.42% | 47.74% | 0.442 | 10.94% | 54.84% |
| VIB | 809 | 49.07% | 50.31% | 0.571 | 10.01% | 67.99% |
| VIC | 788 | 43.53% | 49.54% | 0.359 | 6.85% | 46.95% |
| VJC | 797 | 51.94% | 48.87% | 0.499 | 5.52% | 55.08% |
| VNM | 800 | 58.63% | 51.79% | 0.505 | 5.62% | 61.12% |
| VPB | 806 | 46.28% | 48.45% | 0.524 | 6.20% | 69.23% |
| VPL | 284 | 58.45% | 50.74% | 0.497 | 4.23% | 48.94% |
| VRE | 793 | 53.97% | 48.06% | 0.457 | 10.21% | 70.62% |

## Nhãn chồng lấn và độ bất định

20 phiên tương lai của các ngày liền nhau bị chồng lấn; các mã cùng ngày cũng tương quan. Không xem 22,481 dòng là từng ấy quan sát độc lập.

- Kiểm tra mỗi 20 phiên: 1,141 mẫu, balanced accuracy **52.36%**, AUC **0.504**. Các mẫu của nhiều mã trong cùng ngày vẫn tương quan.
- Bootstrap 100 lần bằng block 20 ngày, giữ các mã cùng ngày đi cùng nhau: khoảng 95% cho balanced accuracy **48.43% – 51.61%**, bao gồm 50%. Đây là ước lượng chẩn đoán, không phải bảo đảm thống kê cho mọi cơ chế phụ thuộc.

## Quyết định và file đã lưu

**Không đạt cả 6 điều kiện quality gate:** AUC ≥ 0,55; balanced accuracy ≥ 52%; accuracy thắng các đối chứng lớp phổ biến đã fit từ train; Brier thắng điểm cố định; recall cả hai lớp ≥ 45%; cận dưới bootstrap > 50%.

Không thay model trong web. Việc thêm dữ liệu 2006 và dùng model phức tạp hơn **chưa chứng minh đã chữa bias hoặc tăng khả năng dự báo**.

Thư mục: `ml/reports/admin_direction_v2_20261025/`:

- `protocol.json`, `selected_before_holdout.json`, `validation.json`: cách chia và chọn model.
- `data_audit.json`, `quarantined_sessions.csv`, `sample_coverage.csv`: dữ liệu thực sự được dùng và phần loại.
- `results.json`, `per_ticker.csv`, `holdout_predictions.csv`: kết quả và từng dự báo để kiểm tra lại.
- `candidate.onnx`, `contract.json`: artifact nghiên cứu. Bản cuối fit lại trên các nhãn đã đủ tương lai tới 2026-10-23; **không phải chính trọng số đã dùng trong test** và chưa được kiểm định forward. Cần hợp đồng đặc trưng mới nếu sau này tích hợp.

ONNX đối chiếu Python có sai lệch lớn nhất **1.26e-07**. Kiểm tra pipeline gồm: thay giá tương lai không làm đổi đặc trưng quá khứ; ngày tương lai bị loại làm nhãn không hợp lệ; purge đúng ranh giới; VN30 chưa có được đánh dấu; điểm “chưa rõ” vẫn tính trong accuracy. **5/5 kiểm tra qua.**

Mã train: `ml/train_stock_direction_v2.py`. Test: `ml/test_stock_direction_v2.py`.
