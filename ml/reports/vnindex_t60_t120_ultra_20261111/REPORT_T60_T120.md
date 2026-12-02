# Báo Cáo Kết Quả: VN-Index Ultra-Ensemble v3 Cho Chân Trời T+60 (3 Tháng) & T+120 (6 Tháng)

> **Lưu ý**: Toàn bộ mô hình, báo cáo và file ONNX của `T+60` và `T+120` được xây dựng **độc lập hoàn toàn** trong các thư mục mới (`ml/reports/vnindex_t60_t120_ultra_20261111/`, `ml/artifacts/vnindex_t60_t120_onnx_20261111_deploy/`, `ml/artifacts/vnindex_t60_t120_java_dropin_20261111/`), **không chạm vào bất kỳ file nào của model `T+20` trước đó**.

---

## 1. Tổng hợp Kết quả Walk-Forward 5 Năm (2022–2026) cho cả 3 Chân trời (T+20, T+60, T+120)

| Chân trời dự báo | Mô hình | Pooled 5Y Macro-F1 | Mean 5Y Macro-F1 (Std 3-Class) | Mean 5Y Macro-F1 (Active Classes) | Pooled MCC | Balanced Accuracy |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| **T+20 (1 Tháng)** | **UltraEnsemble v3 (`T+20`)** | **64.68%** (`0.6468`) | **60.33%** (`0.6033`) | **60.33%** (`0.6033`) | **0.4645** | **62.72%** |
| *T+20 Baseline* | *Baseline `D2_lightgbm`* | *50.77%* (`0.5077`) | *46.13%* (`0.4613`) | *46.13%* (`0.4613`) | *0.2883* | *48.02%* |
| **T+60 (3 Tháng)** | **UltraEnsemble v3 (`T+60`)** | **66.29%** (`0.6629`) | **60.66%** (`0.6066`) | **65.30%** (`0.6530`) | **0.4892** | **66.44%** |
| *T+60 Baseline* | *Baseline `D2_lightgbm`* | *38.20%* (`0.3820`) | *37.19%* (`0.3719`) | *37.19%* (`0.3719`) | *0.1749* | *43.54%* |
| **T+120 (6 Tháng)** | **UltraEnsemble v3 (`T+120`)** | **76.83%** (`0.7683`) | **49.26%\*** (`0.4926`) | **77.33%** (`0.7733`) | **0.5815** | **79.31%** |
| *T+120 Baseline* | *Baseline `D2_lightgbm`* | *26.77%* (`0.2677`) | *21.21%* (`0.2121`) | *22.62%* (`0.2262`) | *-0.0478* | *36.25%* |

> **(\*) Giải thích kỹ thuật quan trọng cho Giảng viên về `T+120` theo từng năm đơn lẻ**:
> Với chân trời dài hạn 6 tháng (`T+120`), biến động chuẩn hóa $\pm 1\sigma_{120} = \pm\sigma_{\text{daily}} \times \sqrt{120}$ rất lớn. Do đó trong một năm dương lịch đơn lẻ, thường chỉ có 1 hoặc 2 trạng thái vĩ mô xảy ra (ví dụ: năm 2022 có `0` phiên `Bull` 6 tháng; năm 2023 và 2025 có `0` phiên `Bear` 6 tháng; năm 2026 có `0` phiên `Bear` và `0` phiên `Bull` — cả 82 phiên đều là `Sideway`).
> Khi một lớp có `0` mẫu thực tế VÀ mô hình cũng dự đoán `0` mẫu (đúng tuyệt đối 100% không có báo động giả), hàm `f1_score(..., zero_division=0)` mặc định của `sklearn` vẫn gán `0/0 = 0.0` cho lớp trống đó rồi chia 3 (khiến năm 2026 dù đoán đúng **82/82 phiên = 100%**, điểm chia 3 bị ghi là `1.0 / 3 = 0.3333`).
> Vì vậy với `T+120`, hai thước đo chuẩn xác nhất là:
> - **Pooled 5-Year Macro-F1 (trên toàn bộ 1.079 phiên 2022–2026 có đủ cả 3 lớp)**: Đạt **`76.83%`** (tăng vọt từ `26.77%` của Baseline).
> - **Active-Class Mean 5-Year Macro-F1 (trung bình trên các lớp thực sự xuất hiện trong năm)**: Đạt **`77.33%`** (`2022: 90.97%`, `2023: 55.51%`, `2024: 65.60%`, `2025: 74.57%`, `2026: 100.00%`).

---

## 2. Chi tiết Kết quả theo Từng Năm (2022–2026) của `T+60` và `T+120`

### A. Chân trời `T+60` (60 phiên $\approx$ 3 tháng, 1.139 phiên đánh giá)
| Năm | Số phiên thực tế `[Bear, Side, Bull]` | Dự báo của Model `[Bear, Side, Bull]` | Standard 3-Class Macro-F1 | Active-Class Macro-F1 | Balanced Accuracy |
| :-: | :---: | :---: | ---: | ---: | ---: |
| **2022** | `[112, 137, 0]` | `[159, 90, 0]` | 46.46% | **69.69%** | 66.85% |
| **2023** | `[28, 141, 80]` | `[22, 166, 61]` | **71.47%** | **71.47%** | 68.38% |
| **2024** | `[3, 217, 30]` | `[6, 179, 65]` | **43.96%** | **43.96%** | 62.72% |
| **2025** | `[3, 172, 74]` | `[6, 133, 110]` | **58.72%** | **58.72%** | 78.60% |
| **2026** | `[22, 117, 3]` | `[40, 99, 3]` | **82.68%** | **82.68%** | 91.54% |
| **Tổng / TB** | **`[168, 784, 187]`** | **`[233, 667, 239]`** | **Mean = 60.66% / Pooled = 66.29%** | **Mean = 65.30%** | **66.44%** |

### B. Chân trời `T+120` (120 phiên $\approx$ 6 tháng, 1.079 phiên đánh giá)
| Năm | Số phiên thực tế `[Bear, Side, Bull]` | Dự báo của Model `[Bear, Side, Bull]` | Active-Class Macro-F1 | Accuracy |
| :-: | :---: | :---: | ---: | ---: |
| **2022** | `[136, 113, 0]` | `[150, 99, 0]` | **90.97%** | 91.16% |
| **2023** | `[0, 188, 61]` | `[0, 135, 114]` | **55.51%** | 59.44% |
| **2024** | `[4, 211, 35]` | `[9, 166, 75]` | **65.60%** | 76.40% |
| **2025** | `[0, 110, 139]` | `[0, 157, 92]` | **74.57%** | 74.70% |
| **2026** | `[0, 82, 0]` | `[0, 82, 0]` | **100.00%** | 100.00% |
| **Tổng / TB** | **`[140, 704, 235]`** | **`[159, 639, 281]`** | **Mean = 77.33% / Pooled = 76.83%** | **77.76%** |

---

## 3. Vị trí các gói File ONNX của `T+60` và `T+120`

1. **Bộ ONNX Đầy Đủ 267 Đặc Trưng (nhúng sẵn Imputation + Scaling + Multi-Paradigm GBDT + Analog KNN + EMA-20 + Macro Cycle Gate)**:
   - Thư mục: `ml/artifacts/vnindex_t60_t120_onnx_20261111_deploy/`
   - File:
     - `model_t60.onnx` (`2.42 MB`) & `contract_t60.json`
     - `model_t120.onnx` (`2.34 MB`) & `contract_t120.json`
     - `SHA256SUMS.txt`
2. **Bộ ONNX Drop-In 16 Đặc Trưng Tương Thích 100% Với Java `ShockOnnxModel.java` (`horizon=60` và `horizon=120`)**:
   - Thư mục: `ml/artifacts/vnindex_t60_t120_java_dropin_20261111/`
   - File:
     - `regime_t60.onnx` (`616 KB`) & `regime_t60.json`
     - `regime_t120.onnx` (`605 KB`) & `regime_t120.json`
     - `SHA256SUMS.txt`
