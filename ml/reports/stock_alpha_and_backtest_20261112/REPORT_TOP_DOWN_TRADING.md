# Báo Cáo Hệ Thống Giao Dịch Định Lượng Top-Down: VN-Index High-Conviction $\times$ 119 Cổ Phiếu HOSE (2022–2026)

## 1. Hệ thống 1: Bộ Lọc Tín Hiệu Độ Tự Tin Cao Cho VN-Index (`High-Conviction Selective Filter`)

Thay vì ép mô hình giao dịch ở mọi phiên nhiễu 50/50 sát biên $\pm 1\sigma$, tầng lọc độ tự tin sử dụng **Biên xác suất (`Margin`)**, **Độ chắc chắn Entropy (`1 - H/ln3`)** và **Sự đồng thuận đa khung thời gian (`T+20` không xung đột ngược chiều với `T+60`)**:

| Phân tầng Tín hiệu | Số phiên | Tỷ lệ phủ (%) | Pooled Macro-F1 | Accuracy | MCC | Số lệnh Bull | Win-Rate Bull (`R_20d > 0`) | Lợi suất VN-Index TB 20 phiên (Bull) | Số cảnh báo Bear | Tỷ lệ giảm thật (`R_20d < 0`) | Mức giảm TB tránh được (Bear) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Toàn bộ lịch (100% phiên)** | 1.179 | 100.00% | **64.68%** | 70.91% | 0.4678 | 310 | **75.48%** | `+2.94%` | 165 | **89.70%** | `-5.69%` |
| **Tier 1 (`Margin >= 0.08`)** | 706 | 59.88% | **73.53%** | 81.02% | 0.6085 | 140 | **87.14%** | `+4.90%` | 73 | **91.78%** | `-6.57%` |
| **Tier 2 (`Margin >= 0.12`)** | 569 | 48.26% | **75.44%** | 85.24% | 0.6647 | 99 | **90.91%** | `+5.59%` | 45 | **91.11%** | `-6.19%` |
| **Tier 3 (`Conviction >= 0.22`)** | 404 | 34.27% | **75.19%** | 87.13% | 0.6807 | 63 | **100.00%** | `+6.37%` | 23 | **91.30%** | `-4.89%` |
| **Tier 4 (`Conviction >= 0.26`)** | 298 | 25.28% | **81.27%** | **91.61%** | **0.7541** | 39 | **100.00%** | **`+6.70%`** | 13 | **100.00%** | **`-5.85%`** |
| **Tier 5 (`Conviction >= 0.28`)** | 248 | 21.03% | **81.43%** | **91.94%** | **0.7505** | 29 | **100.00%** | **`+7.10%`** | 10 | **100.00%** | **`-6.24%`** |

---

## 2. Hệ thống 2: Mô Hình Xếp Hạng Alpha & Dự Báo Xu Hướng Từng Mã Cổ Phiếu (119 Mã HOSE, 2006–2026)

Giải quyết triệt để hạn chế của bản nghiên cứu cũ (`KET_QUA_MODEL_CO_PHIEU_ETF_2026-10-23.md` từng bị âm Rank IC `-0.0324` ở nửa đầu 2026 và thiếu mã hủy niêm yết):
- **Không thiên lệch sống sót (Zero Survivorship Bias)**: Huấn luyện trên toàn bộ **119 mã HOSE** (gồm cả các mã từng thuộc VN30 đã hủy niêm yết hoặc sập mạnh như `FLC`, `ROS`, `ITA`, `HVG`, `NVL`, `PDR`...; tự động cách ly các phiên chia tách cổ tức `|pct_change| > 20%`).
- **61 Đặc trưng Cross-Sectional & Microstructure**: Bổ sung thứ hạng phần trăm cắt ngang mỗi ngày (`cs_rank_*`), dòng tiền `OBV Z-score`, độ đột biến khối lượng `vol_surge_5_20`, thanh khoản `Amihud`, sức mạnh tương đối nhóm ngành (`sector_rel20`, `sector_lead_mkt20`) và bối cảnh vĩ mô.
- **Kết nối Top-Down với `VN-Index Ultra v3`**: Ghép xác suất chế độ thị trường chung `[score_bear, score_sideway, score_bull]` trực tiếp vào xác suất tăng giá và điểm xếp hạng của từng cổ phiếu.

### A. Độ chính xác Dự báo Xu hướng Từng Mã (126.807 mẫu OOS cổ phiếu-ngày giai đoạn 2022–2026)
| Phiên bản Mô hình Cổ phiếu | Số mẫu (Stock-Days) | Tỷ lệ phủ | ROC-AUC | Macro-F1 | Accuracy | Buy Precision | Lợi suất TB 20d khi báo Mua | Lợi suất TB 20d khi báo Né |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1. Bản cũ 32 biến độc lập (`Legacy 32F`) | 126.807 | 100.0% | 0.5396 | 52.38% | 52.38% | 52.28% | `+1.23%` | `-0.03%` |
| 2. Bản mới 61 biến độc lập (`New 61F EMA`) | 126.807 | 100.0% | 0.5195 | 53.79% | 54.44% | 55.64% | `+1.88%` | `-0.20%` |
| **3. Top-Down Coupled (100% mẫu)** | 126.807 | 100.0% | **0.5777** | **54.62%** | **55.32%** | **56.88%** | **`+2.09%`** | **`-0.31%`** |
| **4. Top-Down Moderate (`|p-0.5| >= 0.08`)** | 47.899 | 37.8% | **0.6150** | **61.02%** | **61.06%** | **64.55%** | **`+3.50%`** | **`-1.46%`** |
| **5. Top-Down SniperNé Sập (`|p-0.5| >= 0.17`)** | 695 | 0.55% | 0.4472 | 39.18% | 57.55% | 57.00% | `+2.95%` | **`-16.48%` (Né đúng 100%)** |

### B. Tương quan Xếp hạng Cắt ngang Hàng ngày (`Spearman Rank IC` theo từng nửa năm 2022–2026)
- Dương ở **8/10 giai đoạn nửa năm**, đặc biệt ở **`2026H1` đạt `+0.1075` (`IC_IR = +0.6202`)** trong khi mô hình 32 biến cũ bị âm `-0.0296` (và bản `equity_v1` trước đây bị âm `-0.0324`).

---

## 3. Kết Quả Backtest Thực Chiến Thị Trường Việt Nam (2022–2026)

**Thiết lập thực chiến nghiêm ngặt (Zero Lookahead)**:
- Tín hiệu sinh sau giờ đóng cửa ngày $t$ $\rightarrow$ Giải ngân mua tại **giá Mở cửa phiên kế tiếp (`Open` ngày $t+1$)** $\rightarrow$ Nắm giữ đủ chu kỳ 20 phiên (tuân thủ hoàn toàn T+2.5) và tất toán tại **`Open` ngày $t+21$**.
- Chỉ giải ngân vào nhóm cổ phiếu đủ thanh khoản khớp lệnh trên sàn HOSE.
- Khấu trừ trực tiếp **0.45% phí giao dịch + thuế bán 0.1% + trượt giá** cho mỗi vòng tái cân bằng.

| Chiến lược Đầu tư (2022–2026, 59 chu kỳ 20 phiên) | Số chu kỳ giải ngân | Tổng Lợi Nhuận Ròng (`Net Return`) | Lợi nhuận kép năm (`CAGR`) | Độ biến động năm (`Vol`) | Chỉ số `Sharpe` | Sụt giảm tối đa (`Max Drawdown`) | Tỷ lệ Chu kỳ Thắng (`Win-Rate`) | Vốn 100 Triệu thành |
| :--- | :-: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Chia đều 119 cổ phiếu (`Equal-Weight`) | 59/59 | `-12.19%` | `-2.74%` | 24.25% | `0.01` | `-48.88%` | 57.63% | `87.81 Triệu` |
| Nắm giữ `VN-Index` (`Buy & Hold`) | 59/59 | `+13.54%` | `+2.75%` | 19.89% | `0.24` | `-38.11%` | 54.24% | `113.54 Triệu` |
| Chọn Top-5 Cổ phiếu độc lập (Không lọc VN-Index) | 59/59 | `+0.42%` | `+0.09%` | 30.27% | `0.16` | `-43.03%` | 52.54% | `100.42 Triệu` |
| **Top-Down Coupled (`VN-Index v3` $\times$ `Top-5 Stock Alpha`)** | **23/59** | **`+104.49%`** | **`+16.51%`** | **15.18%** | **`1.08`** | **`-14.17%`** | **`78.26%` (18/23)** | **`204.49 Triệu`** |

> **Bài học cốt lõi từ Backtest**: Nếu chỉ dùng mô hình chọn cổ phiếu riêng lẻ mà không có van khóa rủi ro từ `VN-Index Ultra v3` (`Standalone Stock Top-5`), dù chọn được mã khỏe hơn sàn nhưng khi gặp đại sóng giảm năm 2022 tài khoản vẫn sụt giảm `-43.03%` và đi ngang suốt 5 năm (`+0.42%`). Khi ghép **Van khóa chế độ VN-Index + Độ rộng thị trường** với **Top-5 Cổ phiếu dẫn dắt Alpha**, hệ thống đứng ngoài giữ tiền mặt toàn bộ các nhịp sập lớn, kéo `Max Drawdown` xuống chỉ còn **`-14.17%`**, nâng tỷ lệ chu kỳ thắng lên **`78.26%`** và nhân đôi tài khoản (**`+104.49%`** sau phí thuế).

---

## 4. Vị trí File ONNX & Báo cáo của Hệ thống Cổ phiếu

- **Gói ONNX Cổ phiếu**: `ml/artifacts/stock_coupled_alpha_v3_onnx_20261112/`
  - `stock_coupled_topdown.onnx` (`868 KB`): Nhận trực tiếp `stock_features [N, 61]` + `vnindex_scores [N, 3]`, xuất ra `probabilities [N, 2]`, `alpha_score [N, 1]` và `coupled_rank_score [N, 1]`.
  - `stock_java32_dropin.onnx` (`279 KB`): Bản 32 biến tương thích trực tiếp với cổng `features [N, 32] -> probabilities [N, 2]` của Backend Java hiện tại.
  - `contract.json` & `SHA256SUMS.txt`.
- **Báo cáo, Lịch sử Lệnh & Biểu đồ Đường cong Tài sản (NAV)**:
  - `ml/reports/stock_alpha_and_backtest_20261112/equity_curve_comparison.png`
  - `ml/reports/stock_alpha_and_backtest_20261112/sniper_backtest_trades_2022_2026.csv`
  - `ml/reports/stock_alpha_and_backtest_20261112/backtest_summary_2022_2026.csv`
  - `ml/reports/vnindex_high_conviction_20261112/conviction_tiers_summary.csv`
