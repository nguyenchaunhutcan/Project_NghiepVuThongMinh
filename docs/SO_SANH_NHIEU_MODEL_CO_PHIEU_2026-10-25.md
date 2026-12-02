# So sánh nhiều họ model cổ phiếu — 25/10/2026

Đã hoàn tất 18 cấu hình thuộc 9 họ model và một ensemble (kết hợp) top 3. Toàn bộ là nghiên cứu hồi cứu, không đưa lên web, không đụng model thị trường.

## Cách chọn và kết luận

Model được khóa từ validation trước khi chấm giai đoạn 2023–2026: **Gaussian Naive Bayes**. Không chọn lại theo model đứng đầu bảng đánh giá. Accuracy của model khóa là **50.13%**, balanced accuracy **52.67%**, AUC **0.5368**.

Luôn đoán tăng trên cùng mẫu đạt **53.68%**. Không dùng “trung tính” để loại những dự báo khó khỏi điểm số. Chưa chứng minh đây là xác suất tăng đã hiệu chỉnh hoặc chiến lược giao dịch có lãi.

## Bảng đánh giá 2023–2026

Bảng theo thứ tự model định trước, không xếp lại để chọn người thắng trên test. Mỗi họ chọn cửa sổ 3/5 năm chỉ từ validation 2019–2022.

| Model | Cửa sổ chọn | Accuracy | Balanced accuracy | AUC | Recall tăng | Recall giảm | Brier ↓ |
|---|---|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 5 năm | 52.49% | 52.74% | 0.5313 | 49.39% | 56.08% | 0.2543 |
| LightGBM | 3 năm | 51.27% | 52.24% | 0.5222 | 39.07% | 65.41% | 0.2643 |
| CatBoost | 3 năm | 51.34% | 52.33% | 0.5179 | 38.88% | 65.79% | 0.2671 |
| Random Forest | 3 năm | 52.52% | 53.10% | 0.5457 | 45.17% | 61.03% | 0.2663 |
| Extra Trees | 3 năm | 51.24% | 52.43% | 0.5339 | 36.37% | 68.48% | 0.2557 |
| HistGradientBoosting | 3 năm | 51.16% | 52.06% | 0.5241 | 39.90% | 64.22% | 0.2647 |
| MLP (mạng nơ-ron) | 5 năm | 52.17% | 52.15% | 0.5341 | 52.43% | 51.86% | 0.2694 |
| Gaussian Naive Bayes **(đã khóa)** | 5 năm | 50.13% | 52.67% | 0.5368 | 18.16% | 87.18% | 0.3979 |
| LDA có shrinkage | 5 năm | 52.29% | 52.67% | 0.5347 | 47.50% | 57.85% | 0.2527 |
| Kết hợp top 3 | Top 3 validation | 49.56% | 51.56% | 0.5578 | 24.34% | 78.78% | 0.2736 |

Accuracy là tỷ lệ đoán đúng toàn bộ. Balanced accuracy là trung bình recall tăng và recall giảm, mốc đoán một chiều thường 50%. Recall tăng là phần ca thực sự tăng được nhận ra; recall giảm tương tự. Trong bảng này lớp “giảm” là không tăng, gồm cả giá đứng yên sau20 phiên. AUC đo thứ tự điểm giữa ca tăng/giảm, 0,5 là mốc ngẫu nhiên. Brier đo sai lệch điểm dự báo so kết quả 0/1, thấp hơn tốt hơn; đây là điểm chứ chưa khẳng định xác suất tin cậy.

Khoảng 95% balanced accuracy của model khóa, bootstrap 1.000 khối 20 phiên giữ các mã cùng ngày: **[49.96%; 55.97%]**. Không điều chỉnh cho toàn bộ số lần đã thử qua các nghiên cứu; không phải bằng chứng ngoài mẫu tương lai.

## Các mốc đơn giản trên cùng mẫu

| Cách đoán | Accuracy |
|---|---:|
| Luôn đoán tăng | 53.68% |
| Theo lớp nhiều hơn trong dữ liệu train mỗi quý | 53.68% |
| Theo lớp nhiều hơn của từng mã trong dữ liệu train mỗi quý | 54.47% |

Hai mốc dùng train chỉ dùng dữ liệu quá khứ trước quý, không nhìn nhãn quý đánh giá. Không họ nào trong lần chạy này vượt mốc theo từng mã về accuracy. Ensemble có AUC nhỉnh hơn (0,5578) nhưng accuracy chỉ 49,56% ở ngưỡng cố định; chưa hiệu chỉnh và không dùng kết quả này để đổi lựa chọn đã khóa.

## Kiểm tra chất lượng model khóa

- `auc_at_least_055`: chưa đạt.
- `balanced_at_least_052`: đạt.
- `both_recalls_at_least_045`: chưa đạt.
- `accuracy_beats_baselines`: chưa đạt.
- `brier_beats_train_prior`: chưa đạt.
- `bootstrap_lower_above_05`: chưa đạt.

## Kết quả theo năm của model khóa

| Năm | Accuracy | Balanced | Recall tăng | Recall giảm |
|---|---:|---:|---:|---:|
| 2023 | 42.03% | 48.58% | 7.01% | 90.15% |
| 2024 | 49.81% | 51.23% | 6.47% | 95.99% |
| 2025 | 51.18% | 55.42% | 35.82% | 75.01% |
| 2026 | 57.34% | 52.50% | 18.84% | 86.16% |

## Theo từng mã của model khóa

| Mã | Mẫu | Accuracy | Balanced | AUC |
|---|---:|---:|---:|---:|
| ACB | 868 | 45.05% | 49.90% | 0.4891 |
| BID | 868 | 47.81% | 49.20% | 0.5761 |
| BSR | 780 | 47.31% | 50.40% | 0.4345 |
| CTG | 868 | 46.89% | 53.39% | 0.5787 |
| FPT | 868 | 47.00% | 51.86% | 0.5409 |
| GAS | 868 | 53.11% | 52.59% | 0.4966 |
| GVR | 868 | 51.96% | 54.76% | 0.5574 |
| HDB | 868 | 39.63% | 49.09% | 0.4882 |
| HPG | 868 | 52.19% | 54.94% | 0.5702 |
| LPB | 868 | 45.16% | 52.62% | 0.5387 |
| MBB | 868 | 41.24% | 51.91% | 0.4974 |
| MCH | 783 | 44.19% | 48.36% | 0.4684 |
| MSN | 868 | 54.38% | 52.48% | 0.5342 |
| MWG | 868 | 46.43% | 53.42% | 0.5671 |
| SAB | 868 | 58.99% | 52.49% | 0.5439 |
| SHB | 868 | 58.06% | 55.03% | 0.5178 |
| SSB | 868 | 55.65% | 49.26% | 0.4483 |
| SSI | 868 | 50.35% | 54.44% | 0.5842 |
| STB | 868 | 42.74% | 54.88% | 0.5164 |
| TCB | 868 | 46.20% | 55.70% | 0.5990 |
| TCX | 171 | 56.73% | 51.58% | 0.5541 |
| VCB | 868 | 47.70% | 47.39% | 0.4451 |
| VHM | 868 | 51.61% | 52.95% | 0.5092 |
| VIB | 868 | 47.47% | 51.52% | 0.5294 |
| VIC | 868 | 54.03% | 55.81% | 0.5575 |
| VJC | 868 | 57.37% | 54.82% | 0.5436 |
| VNM | 868 | 57.49% | 51.64% | 0.5499 |
| VPB | 868 | 51.96% | 53.69% | 0.5168 |
| VPL | 284 | 49.30% | 46.95% | 0.5037 |
| VRE | 868 | 59.79% | 56.00% | 0.6301 |

Mã mới có ít mẫu, không suy diễn chất lượng tốt từ accuracy cao trên lịch sử ngắn hoặc lệch lớp.

## Dữ liệu và chống lọt đáp án

Dùng đúng dữ liệu OHLCV DNSE của thí nghiệm trước, 67.830 mẫu có nhãn, 40 feature (32 cũ + 8 khối lượng), chưa có lãi suất hoặc tài chính. Raw SHA256, audit và coverage đã đối chiếu giống lần chạy trước. Phần lớn mã cũ từ 2012, không tuyên bố OHLCV từ 2006. VN30 thiếu trước 2020 được đánh dấu bằng cờ dữ liệu sẵn có.

Train cuốn chiếu mỗi quý; dùng toàn bộ mã có đủ dữ liệu trong cửa sổ 3/5 năm, không ép mã mới có lịch sử trước niêm yết. Dự báo tăng nếu Close(t+20)>Close(t), không tăng là lớp0. Model chỉ dùng cuối phiên t; chưa tính phí/thuế hoặc khả năng khớp lệnh.

```python
train = panel.loc[(panel.date < boundary)
                  & (panel.label_end < boundary)
                  & (panel.date >= boundary - pd.DateOffset(years=years))]
assert train.label_end.max() < boundary
```

Validation 2019–2022 loại nhãn kết thúc sau 31/12/2022. Chọn bằng balanced accuracy rồi AUC. Từng họ chọn một cửa sổ; top3 họ theo validation được kết hợp trung bình điểm, không học trọng số từ test. Ensemble cạnh tranh với từng họ trên validation để khóa champion. Mọi họ được chấm cùng date/ticker/target trên đánh giá; không chọn lại theo bảng test.

```python
ensemble_score = np.mean([member.score.to_numpy() for member in members], axis=0)
```

Các năm 2023–2026 từng được xem trong nghiên cứu trước. Thử nhiều họ tăng rủi ro khớp tình cờ với quá khứ, vì vậy production_eligible=false ngay cả nếu một hàng có điểm cao. Bộ 30 mã hiện tại có thiên lệch sống sót; giá điều chỉnh/corporate actions và khối lượng chưa được xác nhận đầy đủ. Model chưa có thông tin tài chính hay lãi suất mới, không được mô tả như đã có.

## Các họ model và cấu hình chính

- Logistic: tuyến tính, C=0,1, chuẩn hóa.
- LightGBM: 100 cây, 7 lá, regularization20.
- CatBoost: 160 vòng, sâu4, regularization20.
- Random Forest / Extra Trees: 64 cây, sâu7, tối thiểu80 mẫu/lá.
- HistGradientBoosting: 100 vòng, 7 lá, không random early stopping.
- MLP: hai tầng 32/16, 80 vòng tối đa, alpha1, chuẩn hóa, shuffle=False, không random early-stopping split.
- GaussianNB: chuẩn hóa, variance smoothing1e-3; giả định độc lập feature là giới hạn với nhiều chỉ báo tương quan.
- LDA shrinkage: covariance shrinkage tự động, prior hai lớp 0,5.

Mọi learner hỗ trợ sample_weight dùng trọng số cân bằng theo ngày và lớp. StandardScaler chỉ fit trên train với trọng số đó. LDA không hỗ trợ sample_weight ở fit: dùng prior cân bằng và ghi rõ ngoại lệ, không mô tả mọi learner hoàn toàn cùng loss. Ngưỡng quyết định cố định0,5; không sửa theo test. Điểm raw của các họ chưa được calibrate nên Brier cần đọc cùng giới hạn này.

Số quý đánh giá có warning khi fit: Logistic Regression: 0, LightGBM: 0, CatBoost: 0, Random Forest: 0, Extra Trees: 0, HistGradientBoosting: 0, MLP (mạng nơ-ron): 15, Gaussian Naive Bayes: 0, LDA có shrinkage: 0. Warning chi tiết lưu từng quý; MLP chạm số vòng tối đa không có nghĩa đã hội tụ.

## Kiểm tra và file

- 3 unittest mới pass: purge nhãn, ensemble chặn sai thứ tự mẫu, chọn bằng balanced trước AUC.
- Smoke fit cả9 họ trên dữ liệu tổng hợp pass; dữ liệu tổng hợp không dùng vào nghiên cứu thật.
- Tất cả ranh giới train/nhãn kiểm tra pass. 24,586 mẫu đánh giá mỗi model cùng thứ tự/mã/nhãn; 44 file kết quả kiểm tra SHA256 pass.
- 42 file model/optimizer cũ SHA256 không đổi. Không build/deploy hoặc thay cron. Không tạo ONNX mới để đưa lên web.
- Script: `ml/experiment_stock_model_zoo.py`; test: `ml/test_stock_model_zoo.py`.
- Protocol, validation, cấu hình khóa, report.json, per-year/per-ticker, dự báo từng mẫu, cảnh báo và ranh giới train: `ml/reports/stock_model_zoo_20261025/`.
- Model nào chưa đạt cũng giữ đầy đủ kết quả, không chỉ lưu model điểm cao.

Lệnh chạy:

```bash
docker run --rm --cpus=1.5 --memory=1800m \
  --user "$(id -u):$(id -g)" \
  -e OPENBLAS_NUM_THREADS=2 -e OMP_NUM_THREADS=2 \
  -v "$PWD:/workspace" -w /workspace/ml equifolio-equity-research -u \
  experiment_stock_model_zoo.py \
  --snapshot data/research/vn30_2006_20261023 \
  --output reports/stock_model_zoo_20261025
```

Thư mục output phải mới; script từ chối ghi đè lần đã chạy. Lãi suất vẫn cần chuỗi lịch sử có ngày công bố/hiệu lực hợp lệ trước khi thử thêm.
