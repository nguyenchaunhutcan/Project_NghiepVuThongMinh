# Thử khối lượng và lãi suất — 25/10/2026

## Kết luận

Đã train cuốn chiếu 8 cấu hình, chưa đủ tốt để thay model trên web. Chưa train với lãi suất vì thiếu lịch sử có ngày công bố hợp lệ. Không tuyên bố thêm feature là chắc chắn tốt hơn.

## Dữ liệu

Bộ giá dài từ 2006 được giữ nguyên. Khối lượng hai nguồn trên 82.718 ngày-mã trùng có 27.482 trường hợp lệch hơn 5% (33,22%). Không suy ra nguồn nào đúng chỉ bằng chênh lệch. Lần chạy đầu loại đoạn xung đột, chỉ còn 11.702 mẫu có nhãn và thiếu dữ liệu train quá khứ ở quý đầu, nên dừng. Giữ protocol/audit/failure.json ở `ml/reports/stock_volume_walkforward_20261025`.

Lần thay thế dùng OHLCV đồng nhất DNSE, không ghép giá nguồn này với khối lượng nguồn kia. Phần lớn mã cũ có từ 2012, mã niêm yết sau ngắn hơn; VN30 nguồn này từ 11/05/2020, VNINDEX từ 2006. Không tuyên bố thí nghiệm OHLCV phủ cổ phiếu từ 2006. Có 67.830 mẫu có nhãn sau lọc. Chưa xác minh đầy đủ giá điều chỉnh/corporate actions và định nghĩa volume, nên chỉ nghiên cứu.

## Protocol

Logistic/LightGBM × cửa sổ 3/5 năm × có/không 8 feature khối lượng = 8 cấu hình. Nhánh không khối lượng có 32 feature; nhánh có có 40. Chọn bằng balanced accuracy rồi AUC trên 2019–2022, loại nhãn chưa hoàn tất trong giai đoạn đó; khóa lựa chọn trước khi đánh giá 2023–2026. Cập nhật mỗi quý, mọi label_end của train phải trước đầu quý. Không Platt calibration; ngưỡng 0,5; mọi điểm trung tính vẫn tính vào kết quả.

Hai nhánh chấm cùng 24.586 mẫu. Các năm này đã từng được xem ở nghiên cứu trước, không phải test mới hoàn toàn. Nhánh không khối lượng chọn LightGBM 5 năm; nhánh có chọn LightGBM 3 năm. Chênh lệch là giữa hai pipeline được chọn, không quy hết tác dụng cho khối lượng vì cửa sổ cũng khác. Không so trực tiếp với V2 48,55% do nguồn và mẫu khác nhau.

## Kết quả

| Chỉ số | Không khối lượng | Có khối lượng |
|---|---:|---:|
| Đúng tổng thể | 50.68% | 51.33% |
| Đúng cân bằng hai lớp | 50.77% | 52.32% |
| Nhận diện trường hợp tăng | 49.54% | 38.80% |
| Nhận diện trường hợp giảm | 52.00% | 65.84% |
| Tỷ lệ dự báo tăng | 48.82% | 36.65% |
| AUC | 0.5141 | 0.5213 |
| Brier, thấp hơn tốt hơn | 0.2563 | 0.2648 |

Luôn đoán tăng đạt 53.68%. Khoảng 95% của chênh balanced accuracy theo 300 bootstrap khối 20 phiên giữ các mã cùng ngày: [-2.51; 7.24] điểm phần trăm. Chỉ là kiểm tra nội bộ, không thay được dữ liệu dự báo thực tế tương lai.

| Năm | Accuracy không KL | Accuracy có KL | Balanced có KL |
|---|---:|---:|---:|
| 2023 | 42.67% | 44.76% | 47.36% |
| 2024 | 46.57% | 45.38% | 45.79% |
| 2025 | 56.09% | 53.07% | 56.87% |
| 2026 | 57.02% | 63.44% | 62.77% |

## Lãi suất chưa hoàn tất

Đã lưu JSON World Bank FR.INR.DPST: 28 quan sát năm không rỗng từ 1993 đến 2023 (có năm thiếu). Đây là tiền gửi tổng quát theo năm, không phải mức 6/12 tháng theo nhóm ngân hàng, chưa có ngày công bố/vintage xác minh: không dùng train tháng.

Đã lưu tài liệu FiinGroup `/Macro/GetDepositInterestRate`, có kỳ hạn, ngày công bố, ngày hiệu lực, điều kiện tiền gửi và loại khách hàng. Mới có schema, chưa lấy records thực tế hoặc xác minh độ phủ. Link PDF SSI 19/03/2020 và index tài liệu FiinGroup trả403 khi tải trực tiếp. Manifest ghi rõ lỗi. Nguồn và SHA256 ở `ml/data/research/deposit_rate_sources_20261025/`. Không tạo số liệu giả. Chưa chạy nhánh 45 feature.

Nguồn: https://api.worldbank.org/v2/country/VNM/indicator/FR.INR.DPST?format=json&per_page=100 ; https://datafeed.fiingroup.vn/api-datafeed-en/api-macroeconomics/monetary-policies/interest-rates/commercial-bank-deposit-interest-rates .

## Code

Lần đầu: `ml/experiment_stock_volume_walkforward.py` (dừng). Lần đồng nhất nguồn: `ml/experiment_stock_dnse_walkforward.py`. Hai module feature: `stock_volume_features.py`, `stock_interest_features.py`. Không sửa symbol cũ; GitNexus MCP không khả dụng. File protocol lưu hashes trước train, cấu hình, nguyên tắc chọn và giới hạn.

Chặn đáp án tương lai trong mỗi lần fit:

```python
train = panel.loc[(panel.date < boundary)
                  & (panel.label_end < boundary)
                  & (panel.date >= boundary - pd.DateOffset(years=config['years']))]
assert train.label_end.max() < boundary
```

Feature khối lượng tương đối:

```python
mean20 = volume.rolling(20, min_periods=20).mean()
volume_rel20 = volume / mean20 - 1
```

Khối lượng 0/NaN giữ thiếu. Close×Volume chỉ là giá trị giao dịch xấp xỉ, không phải tổng giá trị khớp thực tế hoặc dòng tiền chủ động. Mọi feature dùng dữ liệu tới cuối phiên dự báo.

## Kiểm tra và triển khai

12 unittest về feature và pipeline V2 pass. Kiểm tra mốc train tất cả quý và checksums artifact pass. Script assert hai nhánh cùng date/ticker/target pass. 42 file model/optimizer cũ SHA256 không đổi. Không build/deploy và không sửa cron/model thị trường.

Kết quả chưa đạt: chưa thắng luôn đoán tăng về accuracy; nhận diện tăng còn yếu; Brier xấu hơn khi thêm khối lượng. production_eligible=false. Chưa có ONNX mới được xuất hoặc đưa lên web. Kết quả chi tiết per-year/per-ticker, dự báo từng mẫu và mốc train ở `ml/reports/stock_dnse_walkforward_20261025/`.
