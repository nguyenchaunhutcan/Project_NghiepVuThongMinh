# Kết quả chuyển phương pháp VN-Index sang từng mã — 26/10/2026

Đã thực hiện vòng đầu của kế hoạch: kiểm tra recipe hiện hành, audit dữ liệu, chuyển feature và nhãn, train classifier/forest-density/quantile theo quý, khóa lựa chọn từ validation rồi chấm hồi cứu. Không sửa bundle thị trường, code optimizer hoặc cron; không deploy model mới.

## Kết luận có thể rút ra

Model được khóa trước đánh giá: **B2: classifier71 feature**. Kết quả ba lớp: accuracy **43.62%**, balanced accuracy **37.07%**, macro-F1 **0.3478**, MCC **0.0719**. Đọc cùng recall ba lớp và đối chứng phía dưới, không so trực tiếp với accuracy nhị phân của lần trước.

Trạng thái production_eligible=false: dữ liệu điều chỉnh/corporate actions chưa được xác nhận đầy đủ, lịch sử đánh giá đã xem nhiều lần, chưa có dự báo tiến về phía trước đã đáo hạn, chưa kiểm định giao dịch có phí. Chỉ số cao hơn trên một thước đo không tự cho phép thay model web.

## 1. Dữ liệu

- Đủ 30 mã VN30 hiện tại; index VNINDEX/VN30 là bối cảnh, không phải nhãn thêm để tăng số cổ phiếu.
- 59,425 mẫu có nhãn chung. Ngày feature từ 2012-11-01 đến 2026-09-25; dữ liệu nguồn đóng phiên cuối23/10/2026. Chưa đưa ngày chưa có dữ liệu vào train.
- Lớp giảm/đi ngang/tăng: [8119, 39674, 11632]. Thời gian niêm yết và độ phủ từng mã trong coverage.csv.
- OHLCV một nguồn DNSE, raw32 công cụ kiểm tra SHA256 với crosscheck archive. Không ghép với khối lượng nguồn khác. Phần lớn mã cũ có từ2012, không tuyên bố OHLCV cổ phiếu từ2006.
- Cách ly OHLC/volume không hợp lệ, nhảy giá ngày hơn20%, ngày trùng. Các ngày bị cách ly lưu quarantined_sessions.csv; không sửa giá, forward-fill hoặc xóa ngày calendar để nén chân trời.
- Mọi bản dùng cùng mẫu đã có đủ feature71 và đường giá tương lai hợp lệ. Vì vậy B1 cũng chịu cùng bộ lọc của B2; không quy chênh lệch cho feature khi mẫu khác nhau. Tập này nhỏ hơn67.830 mẫu của vòng trước do cần lịch sử dài hơn cho MACD/feature mới; không so accuracy hai vòng như cùng dữ liệu.
- Việc chấm chỉ giữ đường giá tương lai hợp lệ theo quy tắc định trước cũng có thể tạo thiên lệch đánh giá; tại thời điểm phát hành dự báo chưa biết mẫu nào sẽ bị loại do lỗi dữ liệu tương lai. Kết quả không đại diện đầy đủ mọi tình huống giao dịch thực.
- Chưa có lãi suất/tài chính trong lần này: chưa đủ lịch sử có thời điểm công bố đã xác minh. Không tạo các cột giả từ dữ liệu hiện tại.

## 2. Nhãn giống phương pháp volatility của VN-Index

```text
r20 = log(Close(t+20) / Close(t))
sigma = std(20 log-return quá khứ, ddof=1, chỉ tới t) × sqrt(20)
giảm nếu r20 < -sigma
tăng nếu r20 > sigma
đi ngang nếu -sigma <= r20 <= sigma
```

Sigma0/không hữu hạn bị loại, không thay bằng sigma tương lai. Equality thuộc đi ngang. Mốc t+20 và label_end trên calendar thị trường đầy đủ, không trên chuỗi sau lọc.

“Đi ngang” là chuyển động nhỏ hơn ngưỡng biến động của chính mã, không phải abstention/“không biết”. Tất cả dự báo đi ngang được chấm; không loại để tăng điểm. Với3 lớp, balanced accuracy của luôn đoán một lớp là1/3 nếu cả3 lớp hiện diện, không phải50%.

## 3. Feature và sự khác biệt với bundle gốc

B1:40 feature cũ (32 giá/bối cảnh/cờ và8 volume). B2/D1/D2:71 feature, thêm31:16 directional/shock,6 nến/volume,5 MACD/Bollinger,4 drawdown/downside/flag. feature_mapping.json ghi tên và mapping.

Không bê nguyên trọng số/ETF feature/trọng số fusion của VN-Index sang mã. Bối cảnh market/relative sẵn có được giữ, không coi thay ETF bằng mã riêng là cùng feature. MACD dùng EMA cửa sổ120; signal dùng EMA trên40 MACD gần nhất: adaptation có version, không khẳng định parity feature Java. Drawdown dài thiếu dùng0 và cờ biết dữ liệu; không phải điền giá0. Các feature cần thiết còn thiếu làm mẫu không hợp lệ cho mọi nhánh.

Vòng này pooled30 mã, không ticker-ID và không30 model riêng. Cửa sổ cố định3 năm để tách tác dụng feature/phân phối; chưa thử5 năm. RF48 cây, sâu6, min leaf80, max_features0,5, khác RF300 cây của recipe gốc nhằm giới hạn vòng đầu; đây là chuyển phương pháp, chưa tái hiện nguyên toàn bộ bundle.

## 4. Validation và khóa lựa chọn

Validation2019–2022, nhãn phải đáo hạn tới31/12/2022. Mỗi quý train chỉ dùng label_end trước ngày đầu quý. Chọn theo macro-F1, sau đó balanced accuracy và MCC. Không chọn lại bằng điểm2023–2026.

| Bản | Accuracy | Balanced | Macro-F1 | MCC | Recall giảm / ngang / tăng |
|---|---:|---:|---:|---:|---|
| B1: classifier40 feature | 40.53% | 39.82% | 0.3523 | 0.0830 | 19.2% / 39.2% / 61.1% |
| B2: classifier71 feature | 42.96% | 40.30% | 0.3643 | 0.0846 | 19.0% / 43.8% / 58.1% |
| D1: phân phối lá rừng raw+normalized | 36.42% | 39.64% | 0.3341 | 0.0758 | 27.9% / 31.5% / 59.5% |
| D2: quantile normalized | 40.64% | 36.70% | 0.3382 | 0.0530 | 20.2% / 43.4% / 46.5% |

Điều kiện mở ensemble: D1/D2 phải hơn classifier tốt hơn trong B1/B2 ít nhất0,005 macro-F1, balanced không thấp hơn, thắng F1 ít nhất3/4 năm, recall giảm/tăng không tụt quá0,02.
Không density nào đạt gate: đã dừng mở rộng ensemble/EMA đúng kế hoạch. Không có kết quả E1/E2 thật để báo. Analog và magnitude specialist chưa mở; không coi việc tạo helper EMA là đã train ensemble.

## 5. Đánh giá hồi cứu 2023–2026

Giai đoạn này đã xem trong các thí nghiệm trước, không phải holdout chưa từng nhìn. Bảng theo thứ tự định trước, không lấy dòng cao nhất để đổi lựa chọn đã khóa.

| Bản | Accuracy | Balanced | Macro-F1 | MCC | Recall giảm / ngang / tăng |
|---|---:|---:|---:|---:|---|
| B1: classifier40 feature | 44.00% | 39.05% | 0.3603 | 0.0898 | 38.2% / 49.1% / 29.8% |
| B2: classifier71 feature | 43.62% | 37.07% | 0.3478 | 0.0719 | 34.5% / 50.2% / 26.5% |
| D1: phân phối lá rừng raw+normalized | 41.91% | 36.99% | 0.3423 | 0.0781 | 35.6% / 46.9% / 28.5% |
| D2: quantile normalized | 41.87% | 35.25% | 0.3324 | 0.0623 | 31.9% / 48.4% / 25.4% |
| Đoán lớp phổ biến toàn tập train | 67.84% | 33.33% | 0.2695 | 0.0000 | 0.0% / 100.0% / 0.0% |
| Đoán lớp phổ biến riêng từng mã trong train | 67.84% | 33.33% | 0.2695 | 0.0000 | 0.0% / 100.0% / 0.0% |
| Quy tắc momentum theo sigma | 55.02% | 36.32% | 0.3633 | 0.0580 | 10.8% / 71.6% / 26.6% |

Accuracy: đúng trên toàn mẫu. Balanced: trung bình recall3 lớp, phản ánh việc không bỏ quên lớp ít mẫu. Macro-F1: trung bình F1 từng lớp, xét cả nhận ra và báo nhầm. MCC: mức liên hệ giữa nhãn dự báo và thật, mốc0 gần không có liên hệ. Recall: phần ca thật của lớp đó được nhận ra. Không coi điểm balanced sau reweight-prior là xác suất.

D1 học future log-return raw và normalized, lấy tất cả quan sát train đã trưởng thành ở lá, mỗi cây trọng số như nhau. RF bootstrap chỉ đổi cách chia lá, không đếm lặp mẫu bootstrap trong phân phối. Hai phân phối trộn đều rồi chia theo prior3 lớp train và chuẩn hóa thành decision scores. Đây là phần cốt lõi chuyển từ empirical-forest VN-Index.

D2 train5 quantile0,1/0,25/0,5/0,75/0,9 của z_return bằng LightGBM; lưu quantile gốc, tỷ lệ crossing, và sắp tăng khi tạo khoảng/atoms. Trọng số atoms cố định [0,175;0,2;0,25;0,2;0,175], không tối ưu bằng test. Mapping khối theo ngưỡng±1 và prior không biến score thành xác suất đã hiệu chỉnh.

## 6. Lợi suất/quantile: chỉ số phụ

Không lấy “đi ngang” ra khỏi mẫu. B1/B2 chỉ phân loại, không tự suy ra mức sinh lời hoặc xác suất từ điểm. D1 có mean log-return của phân phối, D2 dùng median: chấm dấu trên toàn mẫu có nhãn, bao gồm cả ca đi ngang. Các chỉ số không cùng mục tiêu với3 lớp nên cần đọc riêng.

- D1: phân phối lá rừng raw+normalized: đúng dấu 46.61%, luôn đoán tăng 51.83%, MAE log-return 0.0729, đủ 21,450 mẫu. Không phải backtest giao dịch.
- D2: quantile normalized: đúng dấu 48.41%, luôn đoán tăng 51.83%, MAE log-return 0.0703, đủ 21,450 mẫu. Không phải backtest giao dịch.
- D2 khoảng q10–q90 phủ 71.89% so mức danh nghĩa80%; crossing 0.86%; độ rộng trung vị 2.367 đơn vị sigma. Chưa gọi là khoảng tin cậy đã calibrate.

| Quantile | Pinball gốc ↓ | Pinball sau sắp xếp ↓ | Quantile hằng từ train ↓ |
|---|---:|---:|---:|
| 0.1 | 0.2332 | 0.2333 | 0.2256 |
| 0.25 | 0.4015 | 0.4013 | 0.3726 |
| 0.5 | 0.5097 | 0.5097 | 0.4722 |
| 0.75 | 0.4456 | 0.4456 | 0.4232 |
| 0.9 | 0.2877 | 0.2877 | 0.2835 |

## 7. Model khóa theo năm

| Năm | Mẫu | Accuracy | Balanced | Macro-F1 | Recall giảm / ngang / tăng |
|---|---:|---:|---:|---:|---|
| 2023 | 2604 | 44.28% | 24.51% | 0.2635 | 5.4% / 58.8% / 9.4% |
| 2024 | 6955 | 24.99% | 30.08% | 0.2345 | 33.5% / 20.3% / 36.4% |
| 2025 | 6780 | 52.77% | 47.93% | 0.4380 | 52.9% / 64.3% / 26.5% |
| 2026 | 5111 | 56.51% | 38.07% | 0.3760 | 32.5% / 68.5% / 13.2% |

## 8. Model khóa theo mã

| Mã | Mẫu | Accuracy | Balanced | Macro-F1 | Recall giảm / ngang / tăng |
|---|---:|---:|---:|---:|---|
| ACB | 770 | 39.48% | 34.46% | 0.2955 | 37.5% / 44.1% / 21.8% |
| BID | 770 | 42.21% | 32.78% | 0.3269 | 29.9% / 52.5% / 15.9% |
| BSR | 584 | 37.50% | 25.90% | 0.2715 | 9.7% / 48.3% / 19.7% |
| CTG | 770 | 49.35% | 44.55% | 0.4121 | 47.1% / 55.4% / 31.2% |
| FPT | 770 | 48.18% | 41.17% | 0.3974 | 33.6% / 56.1% / 33.8% |
| GAS | 770 | 43.77% | 36.13% | 0.3488 | 27.8% / 51.7% / 28.9% |
| GVR | 770 | 54.68% | 39.07% | 0.3873 | 26.9% / 69.2% / 21.1% |
| HDB | 770 | 48.18% | 43.14% | 0.3864 | 40.7% / 54.4% / 34.3% |
| HPG | 770 | 45.19% | 42.46% | 0.3692 | 52.0% / 47.8% / 27.5% |
| LPB | 770 | 42.08% | 37.45% | 0.3674 | 26.5% / 49.4% / 36.5% |
| MBB | 770 | 44.03% | 38.26% | 0.3515 | 29.2% / 48.0% / 37.6% |
| MCH | 587 | 40.55% | 45.42% | 0.3850 | 65.7% / 43.1% / 27.5% |
| MSN | 770 | 45.84% | 35.58% | 0.3441 | 33.9% / 54.0% / 18.9% |
| MWG | 770 | 37.53% | 26.56% | 0.2600 | 20.2% / 45.3% / 14.2% |
| SAB | 770 | 41.30% | 35.16% | 0.3283 | 41.3% / 44.9% / 19.3% |
| SHB | 770 | 45.58% | 39.34% | 0.3650 | 30.1% / 50.6% / 37.3% |
| SSB | 770 | 42.08% | 40.80% | 0.3723 | 33.1% / 43.3% / 46.0% |
| SSI | 770 | 49.48% | 46.27% | 0.4192 | 42.0% / 52.3% / 44.5% |
| STB | 770 | 39.48% | 32.27% | 0.2854 | 33.9% / 46.2% / 16.8% |
| TCB | 770 | 48.18% | 38.64% | 0.3728 | 33.3% / 60.7% / 21.9% |
| TCX | 73 | 27.40% | 17.78% | 0.1863 | 22.2% / 31.1% / 0.0% |
| VCB | 770 | 40.13% | 36.15% | 0.3172 | 43.5% / 43.4% / 21.6% |
| VHM | 770 | 36.10% | 28.59% | 0.2773 | 24.0% / 46.8% / 15.0% |
| VIB | 770 | 47.01% | 41.03% | 0.3791 | 37.3% / 52.2% / 33.6% |
| VIC | 770 | 33.38% | 29.91% | 0.2788 | 30.1% / 41.7% / 17.9% |
| VJC | 770 | 41.69% | 31.86% | 0.2905 | 33.3% / 48.0% / 14.3% |
| VNM | 770 | 43.90% | 37.11% | 0.3420 | 34.7% / 49.2% / 27.5% |
| VPB | 770 | 46.88% | 43.53% | 0.3702 | 39.0% / 48.7% / 42.9% |
| VPL | 186 | 57.53% | 44.77% | 0.3780 | 75.0% / 59.3% / 0.0% |
| VRE | 770 | 43.64% | 32.63% | 0.3235 | 28.2% / 55.9% / 13.8% |

Mã mới ít mẫu hoặc thiếu lớp không phải bằng chứng chắc chắn tốt; xem counts và confusion matrix trong report.json. Với lớp không có mẫu, recall quy ước0 để không nâng điểm nhờ bỏ lớp.

## 9. Kiểm tra chất lượng và bất định

- Chênh macro-F1 model khóa soB2, bootstrap1.000 lần theo khối20 phiên, giữ các mã cùng ngày: CI95% [0.0000; 0.0000].
- Chênh macro-F1 model khóa soB2, bootstrap1.000 lần theo khối60 phiên, giữ các mã cùng ngày: CI95% [0.0000; 0.0000].
- Chẩn đoán feature B2 soB1 sau fit, không dùng chọn model: delta macro-F1 -0.0126; CI95 khối20 [-0.0271; -0.0006], CI95 khối60 [-0.0302; 0.0004]. Không khẳng định lợi thế chỉ từ validation.
- `f1_beats_all_baselines_by001`: chưa đạt.
- `recall_each_at_least025`: đạt.
- `paired_f1_lower_positive_both_blocks`: chưa đạt.
- `wins_at_least3_years`: chưa đạt.

Các kiểm tra bootstrap là nghiên cứu nội bộ trên lịch sử đã xem, chưa điều chỉnh cho mọi nghiên cứu trước. Một model trùng B2 sẽ có chênh0, không được coi là chứng minh cải thiện. Dù gate thống kê đạt, điều kiện nguồn và forward/execution vẫn chưa hoàn tất nên chưa production.

## 10. Code, kiểm tra và tái lập

```python
# Nhãn và ngưỡng chỉ dùng volatility quá khứ của chính mã.
label = np.where(log_return < -sigma, 0,
                 np.where(log_return > sigma, 2, 1))

# Purge đáp án chưa được biết vào thời điểm fit.
train = panel.loc[(panel.date < boundary)
                  & (panel.label_end < boundary)
                  & (panel.date >= boundary - pd.DateOffset(years=3))]
assert train.label_end.max() < boundary
```

```python
# Phân phối trong lá, giữ equality thuộc đi ngang.
bear = np.searchsorted(observed, low, side='left') / len(observed)
bull = 1 - np.searchsorted(observed, high, side='right') / len(observed)
class_mass = [bear, 1-bear-bull, bull]
```

- Script: `ml/train_stock_regime_transfer.py`.
- Feature/source loader: `ml/stock_regime_transfer_features.py`.
- Test: `ml/test_stock_regime_transfer.py`; postprocess: `ml/report_stock_regime_transfer.py`.
- 15 unittest (8 chuyển phương pháp +7 volume/lãi suất) pass; fit-smoke4 nhánh trên dữ liệu tổng hợp pass, không trộn dữ liệu tổng hợp vào train thật.
- Đối chiếu thực tế với helper nhãn VN-Index gốc: FPT khớp 3525 nhãn, sigma error 0.0, HPG khớp 3501 nhãn, sigma error 0.0, TCX khớp 211 nhãn, sigma error 0.0. Chỉ là parity công thức nhãn/sigma, không phải điểm dự báo.
- 30 file kết quả SHA256 pass; 116 ranh giới fit có nhãn kết thúc trước dự báo; cùng mẫu mọi nhánh trong từng giai đoạn; 42 file model/optimizer cũ giữ hash.
- Protocol ghi trước fit; raw/source hashes kiểm tra lại sau fit. Output mới, không ghi đè lần trước.
- Không build/deploy, không sửa lịch15:30, không copy hoặc export đè ONNX thị trường. Không tạo artifact production khi nguồn/forward chưa đạt.

```bash
docker run --rm --cpus=1.5 --memory=1800m \
  --user "$(id -u):$(id -g)" \
  -e OPENBLAS_NUM_THREADS=1 -e OMP_NUM_THREADS=1 \
  -v "$PWD:/workspace" -w /workspace/ml equifolio-equity-research -u \
  train_stock_regime_transfer.py \
  --snapshot data/research/vn30_2006_20261023 \
  --output reports/stock_regime_transfer_20261026
```

## 11. Phần chưa thực hiện

Chưa train30 model riêng, chưa thêm lãi suất/tài chính thiếu nguồn, chưa mở rộng5 năm/hyperparameter search, chưa sao chép toàn bộ analog/magnitude ensemble. Ensemble chỉ chạy nếu validation gate cho phép; trạng thái thực tế ở mục4. Chưa có kiểm chứng dự báo mới chờ đủ20 phiên và chưa backtest giao dịch có phí/khả năng khớp.

Các giới hạn không được giải quyết bằng đổi tên chỉ số hoặc tăng số model. Bước sau phải dựa trên ablation, coverage và lỗi từng mã/năm vừa lưu, không chọn lại tham số để làm đẹp2023–2026.
