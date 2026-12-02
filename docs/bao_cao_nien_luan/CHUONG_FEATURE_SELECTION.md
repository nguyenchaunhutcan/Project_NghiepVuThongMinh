# CHƯƠNG BỔ SUNG. LỰA CHỌN ĐẶC TRƯNG (FEATURE SELECTION) TỪ 257 XUỐNG TẬP RÚT GỌN CHO DỰ BÁO XU HƯỚNG VN-INDEX

> **Ghi chú ghép tài liệu:** Mục này được soạn theo văn phong và ký hiệu thống nhất với báo cáo niên luận chính (`BAO_CAO_NIEN_LUAN_VI.md`). Nhóm thực hiện có thể đặt phần cơ sở lý thuyết và thiết kế vào cuối **Chương 2**, đặt phần kết quả thực nghiệm rút gọn đặc trưng, xếp hạng tầm quan trọng từ trên xuống và đồ thị tác động tin tức vào **Chương 3**, hoặc giữ thành một chương chuyên đề độc lập về `Feature Selection (Boruta, mRMR) -> Feature Ranking -> News Impact Graph`. Hệ thống mã trích dẫn `[FS1]–[FS8]` được tách riêng để không xung đột với danh mục `[T1]–[T9]` hiện có (xem file BibTeX đi kèm tại `docs/bao_cao_nien_luan/feature_selection_refs.bib`).

---

## 1. Đặt vấn đề: Nghịch lý chiều cao trên bộ 257 đặc trưng (`D6_ultra`)

Trong quá trình mở rộng không gian biểu diễn thị trường từ bộ cơ sở `D0` (32 đặc trưng) lên `D6_ultra` (**257 đặc trưng thô**, bao gồm chỉ báo kỹ thuật đa khung, độ rộng 119 cổ phiếu HOSE, cấu trúc khớp lệnh/thỏa thuận, cú sốc biến động, dữ liệu vĩ mô quốc tế, định giá thị trường và sắc thái tin tức), số chiều thực tế đi vào các mô hình sau bước nối cờ thiếu dữ liệu (`MissingIndicator`) tăng gấp đôi lên **514 chiều** trên khoảng 3.909–4.906 phiên huấn luyện tùy fold.

Thực nghiệm trên dữ liệu chuỗi thời gian tài chính cho thấy việc đưa toàn bộ 257 đặc trưng thô vào huấn luyện gây ra ba hệ quả bất lợi:

1. **Đa cộng tuyến (Multicollinearity) và pha loãng độ quan trọng:** Nhiều chỉ báo kỹ thuật và vĩ mô mô tả cùng một hiện tượng (ví dụ các đường biến động `idx_vol20` và `idx_atr14_pct`, hay `stocks_observed_count` và `stocks_return_count`). Khi hai biến có tương quan gần $1{,}0$, thuật toán cây quyết định chia nhỏ mức giảm hàm mất mát (*split gain*) sang cả hai cột, làm suy giảm độ ổn định chọn nhánh; trong khi các mô hình tuyến tính và dựa trên khoảng cách (Logistic Regression, Random Forest với `max_features='sqrt'`) bị loãng không gian tìm kiếm.
2. **Tỷ lệ tín hiệu trên nhiễu (Signal-to-Noise Ratio) thấp và quá khớp ngoài mẫu:** Dữ liệu chứng khoán mang tính phi dừng (*non-stationary*). Các đặc trưng bổ sung có tương quan ngẫu nhiên với giai đoạn quá khứ dễ bị mô hình ghi nhớ (*overfitting*), khiến điểm Macro-F1 ngoài mẫu suy giảm khi bước sang chế độ thị trường mới [FS7].
3. **Chi phí tính toán và độ phức tạp triển khai:** Huấn luyện và suy luận trên 514 chiều làm chậm chu kỳ cập nhật (*refit*) và làm tăng khó khăn khi giải trình đóng góp của từng biến trước hội đồng chuyên môn.

Do đó, thay vì dừng ở bước loại bỏ thủ công 10 cột ngắn hạn (`D4` 243 $\rightarrow$ `D5` 233 $\rightarrow$ `D6` 257), hệ thống cần áp dụng các thuật toán **Lựa chọn đặc trưng (Feature Selection)** một cách có hệ thống để chắt lọc từ 257 đặc trưng ban đầu xuống tập con gọn nhẹ ($K \in \{20, 35, 50, 75, 100\}$) với mục tiêu giữ vững hoặc cải thiện hiệu năng dự báo ngoài mẫu.

---

## 2. Cơ sở lý thuyết và các kỹ thuật Lựa chọn đặc trưng

Theo phân loại kinh điển của Guyon & Elisseeff (2003) [FS1], Chandrashekar & Sahin (2014) [FS4] và Li et al. (2017) [FS5], các phương pháp Feature Selection được chia thành ba nhánh nền tảng cùng hướng tiếp cận hiện đại dựa trên trí tuệ nhân tạo giải thích được (XAI) và quy trình lai (Hybrid) [FS7]:

### 2.1. Nhóm phương pháp Lọc (Filter Methods)

Filter đánh giá và xếp hạng từng đặc trưng độc lập với thuật toán học máy thông qua các đại lượng thống kê hoặc lý thuyết thông tin [FS1, FS4].

- **Thông tin tương hỗ (Mutual Information – MI):** Đo lường mức độ phụ thuộc tổng quát (bao gồm cả quan hệ phi tuyến) giữa đặc trưng $X_j$ và nhãn mục tiêu $Y \in \{0, 1, 2\}$:
  $$I(X_j; Y) = \sum_{y \in \mathcal{Y}} \int p(x_j, y) \log \frac{p(x_j, y)}{p(x_j)p(y)} \, dx_j$$
  Đặc trưng có $I(X_j; Y)$ càng lớn càng giúp giảm độ bất định của nhãn thị trường. Tuy nhiên, MI thuần túy vẫn có thể chọn nhiều biến giống nhau nếu chúng cùng liên quan mạnh tới $Y$.
- **mRMR (Minimum Redundancy – Maximum Relevance, Peng et al., 2005 [FS2]):** Khắc phục nhược điểm dư thừa của MI bằng cách chọn tham lam (*greedy*) từng đặc trưng $X_j \notin S$ sao cho tối đa hóa hiệu số giữa độ liên quan với nhãn (chuẩn hóa) và mức trùng lặp trung bình với tập $S$ đã chọn:
  $$\max_{X_j \in \mathcal{F} \setminus S} \left[ \widetilde{I}(X_j; Y) - \frac{1}{|S|} \sum_{X_k \in S} |r(X_j, X_k)| \right]$$
  trong đó $\widetilde{I}(X_j; Y)$ là MI chuẩn hóa và $|r(X_j, X_k)|$ là trị tuyệt đối hệ số tương quan tuyến tính Pearson giữa hai đặc trưng.

### 2.2. Nhóm phương pháp Nhúng (Embedded Methods)

Embedded tích hợp trực tiếp cơ chế chọn biến vào quá trình tối ưu hàm mất mát khi huấn luyện mô hình [FS1, FS5]:

- **Chuẩn hóa thưa $L_1$ (LASSO Logistic Regression):** Bổ sung thành phần phạt $\ell_1$ vào hàm mục tiêu phân loại đa lớp, ép trọng số của các biến nhiễu hoặc dư thừa về bằng $0$:
  $$\min_{W} \; \mathcal{L}_{\text{CE}}(W; X, Y) + \frac{1}{C} \sum_{c=1}^{3} \|w_c\|_1$$
  Điểm quan trọng của đặc trưng $j$ được tổng hợp theo $\sum_{c=1}^{3} |w_{c,j}|$.
- **Độ quan trọng phân nhánh cây (Tree Split Gain):** Các mô hình Gradient Boosting như LightGBM tự động đo tổng mức giảm hàm mất mát (*gain*) trên mọi nút chia nhánh sử dụng đặc trưng $X_j$.

### 2.3. Nhóm phương pháp Bao bọc (Wrapper Methods) và Boruta

Wrapper sử dụng trực tiếp hiệu năng hoặc cơ chế đối chứng từ mô hình cây quyết định để đánh giá tập đặc trưng phù hợp với tương tác phi tuyến [FS1, FS4]:

- **Loại bỏ đệ quy đặc trưng (Recursive Feature Elimination – RFE):** Huấn luyện mô hình trên tập biến hiện tại, loại bỏ dần nhóm đặc trưng có gain thấp nhất theo từng bước (*step*) và lặp lại cho đến khi đạt kích thước $K$.
- **Thuật toán Boruta (Kursa & Rudnicki, 2010 [FS3]):** Khác với các thuật toán tìm *tập con tối thiểu (minimal-optimal)*, Boruta giải quyết bài toán **All-Relevant Feature Selection** — tức xác định toàn bộ mọi đặc trưng có tín hiệu thật sự tốt hơn nhiễu ngẫu nhiên. Cơ chế gồm 4 bước lặp trên từng fold huấn luyện:
  1. **Tạo biến giả (*Shadow Features*):** Nhân bản và hoán vị ngẫu nhiên (*permutation*) từng đặc trưng gốc $X_j$ qua các mẫu để thu được $X_j^{\text{shadow}}$ nhằm phá vỡ hoàn toàn liên hệ với nhãn $Y$ nhưng vẫn giữ nguyên phân phối biên.
  2. **Đo tầm quan trọng trên mô hình rừng cây cân bằng lớp:** Huấn luyện `RandomForestClassifier` (300 cây, `class_weight="balanced_subsample"`, `max_depth=8`) trên 514 cột ghép `[X | X_shadow]` và thu thập Z-score tầm quan trọng cây cho cả biến thật $Z_j$ lẫn biến giả $Z_j^{\text{shadow}}$.
  3. **Kiểm định nhị thức và hiệu chỉnh FDR:** Lấy ngưỡng phân vị $\tau_{0{,}95} = \text{Percentile}_{95}(Z^{\text{shadow}})$ làm chuẩn đối chứng. Sau $T_{\max} = 40$ vòng lặp, một biến được ghi nhận số lần thắng (*hits*) khi $Z_j > \tau_{0{,}95}$ và được phân nhóm bằng kiểm định nhị thức hai phía ($p_0 = 0{,}5$) có hiệu chỉnh **Benjamini–Hochberg FDR ($\alpha = 0{,}01$)**:
     - **Confirmed:** Tín hiệu vượt trội ngưỡng biến giả có ý nghĩa thống kê.
     - **Tentative:** Chưa đủ bằng chứng bác bỏ $H_0$ sau 40 vòng.
     - **Rejected:** Tín hiệu kém hơn hoặc không khác biệt so với biến giả ngẫu nhiên (nhiễu thuần túy).
- **Quy trình lai hai tầng `Boruta + mRMR` [FS2, FS3]:** Vì Boruta chỉ lọc nhiễu (*All-Relevant*) mà vẫn giữ lại các biến đa cộng tuyến nếu chúng cùng vượt biến giả, hệ thống kết hợp **Boruta $\rightarrow$ mRMR**: dùng Boruta loại bỏ nhóm `Rejected` trước, sau đó chạy `mRMR` trên tập `Confirmed` để khử trùng lặp và chắt lọc về tập tối ưu tối giản (*Minimal-Optimal*) $K \in \{35, 50\}$.

### 2.4. Nhóm XAI và Quy trình Lai 2 tầng (TreeSHAP & Hybrid)

- **TreeSHAP (Lundberg & Lee, 2017 [FS6]):** Dựa trên giá trị Shapley trong lý thuyết trò chơi hợp tác, phân bổ công bằng đóng góp biên của mỗi đặc trưng vào đầu ra mô hình cây quyết định trên tất cả các tổ hợp con. Độ quan trọng toàn cục của đặc trưng $j$ được tính bằng trung bình trị tuyệt đối giá trị SHAP qua mọi mẫu train và mọi lớp:
  $$\phi_j^{\text{global}} = \frac{1}{N \cdot |\mathcal{Y}|} \sum_{i=1}^{N} \sum_{c=1}^{3} |\phi_{i,c,j}|$$
- **Quy trình Lai 2 tầng (`hybrid_corr_shap`, theo định hướng tổng quan tài chính của Htun et al., 2023 [FS7]):** Xếp hạng 257 đặc trưng theo $\phi_j^{\text{global}}$ giảm dần; sau đó duyệt tuần tự và loại bỏ (đẩy xuống cuối bảng) bất kỳ đặc trưng nào có hệ số tương quan $|r| > 0{,}90$ với một đặc trưng mạnh hơn đã được giữ lại trước đó. Cách làm này vừa loại bỏ đa cộng tuyến tường minh vừa bảo toàn thứ tự đóng góp phi tuyến của TreeSHAP.

### 2.5. Nguyên tắc Walk-Forward và Nested Walk-Forward chống rò rỉ dữ liệu

Trong bài toán chuỗi thời gian tài chính, việc chạy Feature Selection hay chọn ngưỡng kích thước $K$ dựa trên điểm số của tập test tương lai đều gây **rò rỉ thông tin chọn lọc (Selection Bias / Data Leakage)** [FS7]. Hệ thống áp dụng hai lớp bảo vệ nghiêm ngặt:

1. **Purged Expanding Walk-Forward:** Tại mỗi mốc đánh giá $t_{\text{test\_start}}$ (5 năm 2022–2026), bộ tiền xử lý (`SimpleImputer` median, `StandardScaler`), ma trận tương quan và toàn bộ các thuật toán chọn đặc trưng (bao gồm Boruta và mRMR) **chỉ được `fit` duy nhất trên tập mẫu huấn luyện đã trưởng thành nhãn (`mature_train_ids`)**:
   $$\text{Date}_i < t_{\text{test\_start}} \quad \land \quad \text{label\_end\_date}_i < t_{\text{test\_start}}$$
2. **Nested Walk-Forward (`nested_wf_auto`):** Để kiểm chứng chọn phương pháp và số lượng đặc trưng $K$ một cách hoàn toàn không thiên lệch, tại mỗi fold $t_{\text{test\_start}}$, tập train tiếp tục được tách thành tập **inner-train** và **252 phiên inner-validation** gần nhất trước $t_{\text{test\_start}}$ (tuân thủ điều kiện purged `label_end_date < inner_val_start`). Tập tối ưu `(selector, K)` được chọn hoàn toàn dựa trên `Macro-F1` nội bộ của inner-validation trên các ứng viên (`baseline_257`, `boruta_confirmed`, `boruta_mrmr_K35`, `boruta_mrmr_K50`, `mrmr_K50`, `mi_K50`), rồi mới huấn luyện lại trên toàn bộ `mature_train` và chấm điểm duy nhất một lần trên tập outer-test.

### 2.6. Cơ sở định lượng Đồ thị tác động Tin tức – Đặc trưng – VN-Index

Sau khi chọn và xếp hạng tập đặc trưng cốt lõi, giai đoạn tiếp theo mô hình hóa chuỗi truyền dẫn **`Tin tức tài chính -> Đặc trưng cốt lõi -> Xu hướng VN-Index`** theo ba thước đo bổ trợ:

- **Kiểm định nhân quả Granger đa độ trễ ($L \in \{1, 3, 5\}$ phiên) (Granger, 1969 [FS8]):** Xác định xem chuỗi tín hiệu chủ đề tin tức $N_t$ (đã áp dụng quy tắc dịch ngày cho bài đăng sau 15:00) có cung cấp thông tin dự báo bổ sung cho chuỗi đặc trưng $X_t$ sau khi đã kiểm soát $L$ độ trễ của chính $X_t$ hay không thông qua thống kê $F$ của hai mô hình hồi quy OLS:
  $$X_t = \alpha + \sum_{l=1}^{L} \beta_l X_{t-l} + \varepsilon_t \quad \text{vs.} \quad X_t = \alpha + \sum_{l=1}^{L} \beta_l X_{t-l} + \sum_{l=1}^{L} \gamma_l N_{t-l} + u_t$$
- **Nghiên cứu sự kiện (Event Study $\Delta_5 Z$):** Đo phản ứng biên chuẩn hóa (theo độ lệch chuẩn $\sigma$) của đặc trưng $X$ trong cửa sổ 5 phiên kể từ ngày xảy ra cú sốc tin tức thuộc chủ đề $\mathcal{T}$ (những phiên cường độ chủ đề hoặc áp lực tin tiêu cực vượt ngưỡng phân vị cao):
  $$\Delta_5 Z = \mathbb{E}\left[Z(X_{t+5}) - Z(X_t) \mid \text{Event}_{t} \in \mathcal{T}\right]$$
  kèm kiểm định $t$-test độc lập so với phân phối nền các phiên không sự kiện và tương quan hạng Spearman đồng thời.
- **Liên kết tầng 2 (`Đặc trưng cốt lõi -> Xu hướng VN-Index`):** Định lượng bằng trị tuyệt đối và dấu tương quan kỳ vọng của **TreeSHAP** ($\bar{\phi}_{j, \text{Bull}} - \bar{\phi}_{j, \text{Bear}}$) nhằm phân biệt rõ biến nào khi tăng cao đẩy thị trường về pha **Bull (+)** hay pha **Bear (-)**.

---

## 3. Thiết kế thực nghiệm trên 257 đặc trưng (`D6_ultra`)

- **Dữ liệu và giao thức:** Thực nghiệm sử dụng `super_dataset.parquet` (5.187 phiên VN-Index, 03/01/2006–28/10/2026) và 5 fold đóng băng 2022–2026 (`folds.json`, tổng **1.179 phiên test**). Số mẫu train mở rộng qua từng fold lần lượt là 3.909 (2022), 4.158 (2023), 4.407 (2024), 4.657 (2025) và 4.906 (2026).
- **Đối sánh toàn diện:** Đánh giá 7 kỹ thuật (`filter_mi`, `filter_mrmr`, `embedded_l1`, `embedded_lgbm_gain`, `wrapper_rfe`, `xai_treeshap`, `hybrid_corr_shap`) tại 6 ngưỡng kích thước tập đặc trưng $K \in \{20, 35, 50, 75, 100, 257\}$ trên 4 mô hình (`lightgbm`, `xgboost`, `random_forest`, `logistic`), tổng cộng **840 lượt đánh giá fold** (`ml/experiment_feature_selection_d6.py`).
- **Kiểm chứng tương đương tiền xử lý:** Tại Fold 2022, phép tiền xử lý vector hóa khớp tuyệt đối với pipeline chuẩn trong `train_vnindex_single_models_full.py` với sai số tối đa nhỏ hơn $10^{-5}$ (`[PARITY PASS]`).
- **Độ ổn định tập đặc trưng (Feature Stability):** Đo bằng chỉ số tương đồng **Jaccard** trung bình qua $\binom{5}{2} = 10$ cặp fold từ 2022 đến 2026:
  $$\text{Jaccard}(S_a, S_b) = \frac{|S_a \cap S_b|}{|S_a \cup S_b|}$$

---

## 4. Kết quả thực nghiệm rút gọn trên các mô hình đơn lẻ

### 4.1. Tổng hợp mức cải thiện giữa bản 257 đặc trưng và bản rút gọn

Bảng dưới đây đối chiếu cấu hình dùng toàn bộ **257** đặc trưng (`D6_ultra`) với cấu hình rút gọn tốt nhất và mốc chuẩn thực dụng **$K = 50$** (cắt giảm **80,5%** số chiều) cho từng mô hình trên 5 năm Walk-Forward:

| Mô hình | Cấu hình | Số features $K$ | Giảm chiều | Mean 5Y Macro-F1 | Chênh lệch Mean | Pooled Macro-F1 | Accuracy TB | Bear Recall TB | Thời gian fit/fold |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **LightGBM** | Baseline Full (`D6_ultra`) | 257 | 0,0% | 43,15% | — | 46,52% | 56,86% | 29,19% | 8,89s |
| **LightGBM** | **`filter_mi` (Tốt nhất)** | **50** | **-80,5%** | **47,81%** | **+4,66 đ%** | **54,48%** | **64,07%** | **30,81%** | **1,45s** |
| **LightGBM** | `filter_mrmr` | 50 | -80,5% | 47,34% | +4,20 đ% | 52,11% | 63,29% | 29,26% | 1,50s |
| **XGBoost** | Baseline Full (`D6_ultra`) | 257 | 0,0% | 46,93% | — | 52,39% | 59,76% | 32,36% | 10,27s |
| **XGBoost** | **`filter_mi` (Mean cao nhất)** | **100** | **-61,1%** | **49,13%** | **+2,20 đ%** | 53,87% | 61,74% | **37,62%** | 3,11s |
| **XGBoost** | **`filter_mi` (Pooled cao nhất)** | **50** | **-80,5%** | 48,15% | +1,22 đ% | **56,54%** | **64,19%** | 37,30% | **1,82s** |
| **XGBoost** | `filter_mrmr` | 50 | -80,5% | 47,68% | +0,75 đ% | 54,58% | 62,53% | 38,59% | 1,63s |
| **Random Forest** | Baseline Full (`D6_ultra`) | 257 | 0,0% | 35,27% | — | 38,44% | 60,71% | 1,20% | 3,09s |
| **Random Forest** | **`embedded_l1` (Tốt nhất)** | **20** | **-92,2%** | **42,30%** | **+7,03 đ%** | **47,10%** | 58,16% | **28,40%** | **1,54s** |
| **Random Forest** | `filter_mrmr` | 50 | -80,5% | 40,03% | +4,77 đ% | 44,63% | 60,69% | 19,72% | 1,90s |
| **Logistic Reg.** | Baseline Full (`D6_ultra`) | 257 | 0,0% | 29,62% | — | 31,33% | 47,11% | 14,35% | 1,81s |
| **Logistic Reg.** | **`xai_treeshap` (Tốt nhất)** | **35** | **-86,4%** | **33,45%** | **+3,83 đ%** | **38,18%** | 47,55% | **44,48%** | **0,20s** |
| **Logistic Reg.** | `filter_mi` | 50 | -80,5% | 31,37% | +1,75 đ% | 34,71% | **49,80%** | 13,80% | 0,22s |

**Nhận xét chính:**
- **Cả 4 họ mô hình đều tăng điểm khi cắt giảm mạnh số đặc trưng:** Khi bỏ bớt các biến nhiễu và trùng lặp từ bộ 257 đặc trưng, LightGBM tăng **+4,66 điểm %** Mean 5Y Macro-F1 (và **+7,96 điểm %** Pooled Macro-F1 tại $K=50$), XGBoost tăng **+2,20 điểm %** Mean F1 tại $K=100$ (và đạt **56,54% Pooled Macro-F1** tại $K=50$), Random Forest tăng **+7,03 điểm %** (giải quyết tình trạng Bear Recall chỉ còn 1,20% ở bản 514 chiều, phục hồi lên **28,40%**), và Logistic Regression tăng **+3,83 điểm %**.
- **Mốc tối ưu cân bằng ($K = 50$):** Cắt giảm **80,5%** đặc trưng (còn 100 chiều sau cờ thiếu thay vì 514 chiều) giúp tăng tốc độ huấn luyện gấp **5,6–6,1 lần** cho XGBoost và LightGBM trong khi vẫn vượt xa kết quả dùng đủ 257 cột.

### 4.2. Đường cong hiệu năng theo $K$ và độ ổn định tập đặc trưng

Bảng chi tiết Mean 5Y Macro-F1 (%) của hai mô hình GBDT chủ lực (`lightgbm` và `xgboost`) qua 7 kỹ thuật tại các mốc $K$:

| Mô hình | Kỹ thuật Feature Selection | K=20 | K=35 | K=50 | K=75 | K=100 | K=257 (Full) | Jaccard Stability (K=50) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `lightgbm` | `filter_mi` | 41,61% | 45,44% | **47,81%** | 42,67% | 41,06% | 43,15% | **0,846** (44/50 cả 5 năm) |
| `lightgbm` | `filter_mrmr` | 39,50% | 43,65% | **47,34%** | 45,80% | 42,77% | 43,15% | **0,787** (39/50 cả 5 năm) |
| `lightgbm` | `embedded_l1` | 34,08% | 41,12% | 39,37% | 42,10% | 39,70% | 43,15% | 0,691 (31/50 cả 5 năm) |
| `lightgbm` | `embedded_lgbm_gain` | 41,61% | 39,38% | 42,54% | 39,94% | 43,01% | 43,15% | 0,696 (32/50 cả 5 năm) |
| `lightgbm` | `wrapper_rfe` | 39,73% | 39,86% | 42,77% | 41,32% | 41,74% | 43,15% | 0,695 (32/50 cả 5 năm) |
| `lightgbm` | `xai_treeshap` | 41,00% | 41,44% | 40,39% | 41,71% | 41,22% | 43,15% | 0,666 (32/50 cả 5 năm) |
| `lightgbm` | `hybrid_corr_shap` | 41,06% | 42,40% | 38,97% | 38,83% | 38,56% | 43,15% | 0,664 (31/50 cả 5 năm) |
| `xgboost` | `filter_mi` | 42,49% | 46,44% | **48,15%** | **48,78%** | **49,13%** | 46,93% | **0,846** |
| `xgboost` | `filter_mrmr` | 38,78% | 44,38% | **47,68%** | 46,63% | **48,40%** | 46,93% | **0,787** |
| `xgboost` | `embedded_lgbm_gain` | 41,21% | 42,96% | 45,50% | 47,02% | 47,45% | 46,93% | 0,696 |
| `xgboost` | `wrapper_rfe` | 41,28% | 44,18% | 43,40% | 46,00% | 46,65% | 46,93% | 0,695 |
| `xgboost` | `xai_treeshap` | 41,98% | 44,07% | 44,01% | 45,09% | 43,96% | 46,93% | 0,666 |
| `xgboost` | `hybrid_corr_shap` | 41,60% | 41,04% | 43,67% | 43,09% | 45,31% | 46,93% | 0,664 |

**Lý giải học thuật tại sao Filter (`filter_mi`, `filter_mrmr`) vượt trội Embedded/Wrapper cây trên dữ liệu VN-Index:**
1. Nhóm Filter đánh giá dựa trên phân phối thông tin tương hỗ độc lập mô hình, có độ ổn định xuyên thời gian rất cao (Jaccard **0,846** cho `filter_mi` và **0,787** cho `filter_mrmr` tại $K=50$), tránh bị **selection overfitting** vào cấu trúc chia cây cụ thể của dữ liệu lịch sử như `embedded_lgbm_gain` hay `wrapper_rfe` (Jaccard ~0,66–0,70).
2. Ngoài ra, bộ lọc `filter_mi` vẫn giữ lại được một số đặc trưng vĩ mô/độ rộng bổ trợ tốt cho phép lấy mẫu cột (`colsample_bytree = 0.8`) của XGBoost và LightGBM, trong khi các bộ cực trị hoặc L1 chỉ giữ một nhóm biến hẹp dẫn đến mất đa dạng cây.

![Đường cong hiệu năng theo số lượng đặc trưng K so với Boruta và Nested Walk-Forward](assets/fig3_macro_f1_vs_k.png)
*Hình 1. Đường cong hiệu năng Mean 5Y Macro-F1 (%) theo số lượng đặc trưng $K \in \{20, 35, 50, 75, 100, 257\}$ đối chiếu với ngưỡng Boruta Auto (~222 đặc trưng) và Nested Walk-Forward Auto.*

### 4.3. Phân tích đa cộng tuyến và Top đặc trưng cốt lõi được chọn

Bộ lọc tương quan $|r| > 0{,}90$ trong `hybrid_corr_shap` phát hiện trung bình **34,0 / 257 đặc trưng** mỗi fold bị trùng thông tin nặng với một biến có TreeSHAP cao hơn. Một số cặp tiêu biểu xuất hiện ở 4–5/5 folds gồm:

| Đặc trưng bị loại | Trùng thông tin với (giữ lại) | Tần suất | $|r|$ trung bình | Mean TreeSHAP (loại vs giữ) |
|---|---|---:|---:|---:|
| `stocks_return_count` | `stocks_observed_count` | 5/5 | 1,0000 | 0,00244 vs 0,05375 |
| `ext_cal_cos_month` | `ext_cal_cos_doy` | 5/5 | 0,9551 | 0,01017 vs 0,05392 |
| `ext_cal_sin_month` | `ext_cal_sin_doy` | 5/5 | 0,9545 | 0,00566 vs 0,03820 |
| `idx_ret5` | `stocks_equal_return_mean5` | 5/5 | 0,9469 | 0,00034 vs 0,00288 |
| `idx_vol60` | `shock_downside_hv60` | 5/5 | 0,9460 | 0,05632 vs 0,12014 |
| `idx_log_volume` | `stocks_observed_count` | 5/5 | 0,9346 | 0,00964 vs 0,05375 |
| `vn100_vol20` | `vn30_vol20` | 5/5 | 0,9298 | 0,03793 vs 0,06187 |
| `idx_drawdown120` | `shock_drawdown252` | 5/5 | 0,9118 | 0,01003 vs 0,08633 |
| `stocks_down_fraction` | `stocks_equal_return1` | 5/5 | 0,9116 | 0,00006 vs 0,00051 |
| `idx_atr14_pct` | `idx_vol20` | 5/5 | 0,9031 | 0,04513 vs 0,11093 |
| `idx_dist_ma50` | `idx_macd_pct` | 4/5 | 0,9602 | 0,00368 vs 0,00723 |
| `ext_sp500_dist_ma50` | `ext_nasdaq_dist_ma50` | 4/5 | 0,9371 | 0,00558 vs 0,00972 |

![Ma trận tương quan các cặp đặc trưng đa cộng tuyến tiêu biểu](assets/fig4_collinearity_heatmap.png)
*Hình 2. Ma trận tương quan $|r|$ giữa nhóm các cặp đặc trưng đa cộng tuyến tiêu biểu vượt ngưỡng $0{,}90$ trong bộ 257 đặc trưng `D6_ultra`.*

Khi thống kê Top 35 đặc trưng đồng thuận cao nhất qua 5 năm (`hybrid_corr_shap`), **100% đều xuất phát từ `D0`–`D4`**, còn **0/24 đặc trưng tự động thêm mới của `D6_ultra` (các biến `vel5_*`, `vel10_*`, `inter_*`) lọt được vào Top 35**.

### 4.4. Thực nghiệm Boruta, kết hợp Boruta + mRMR và Nested Walk-Forward

Để đáp ứng trực tiếp yêu cầu kiểm chứng thuật toán **Boruta** [FS3], quy trình hai tầng **Boruta + mRMR** [FS2, FS3] và loại bỏ hoàn toàn nghi ngại rò rỉ tham số $K$ thông qua **Nested Walk-Forward**, thực nghiệm mở rộng (`ml/experiment_boruta_mrmr_ranking.py`, báo cáo tại `ml/reports/boruta_mrmr_20261119/REPORT.md`) thu được các kết quả định lượng sau:

#### a) Kết quả sàng lọc All-Relevant của Boruta qua 5 năm Walk-Forward (257 đặc trưng)

| Fold test | Số mẫu Train | Confirmed | Tentative | Rejected | Số vòng | Thời gian chạy |
|---:|---:|---:|---:|---:|---:|---:|
| **2022** | 3.909 | **219** | 26 | 12 | 40 | 103,8s |
| **2023** | 4.158 | **222** | 16 | 19 | 40 | 126,5s |
| **2024** | 4.407 | **223** | 17 | 17 | 40 | 152,9s |
| **2025** | 4.657 | **223** | 21 | 13 | 40 | 118,2s |
| **2026** | 4.906 | **224** | 18 | 15 | 40 | 118,3s |
| **Trung bình** | — | **222,2 / 257** | **19,6** | **15,2** | 40 | 123,9s/fold |

![Kết quả thuật toán Boruta trên 257 đặc trưng](assets/fig1_boruta_status.png)
*Hình 3. Phân bố Z-score của Boruta so với ngưỡng biến giả Shadow phân vị thứ 95 ($Z = 0$): các đặc trưng Confirmed dẫn đầu so với nhóm biến Rejected tiêu biểu bị loại.*

#### b) Hiệu năng ngoài mẫu: Boruta thuần túy, Boruta + mRMR và Nested Walk-Forward (2022–2026, 1.179 phiên)

| Mô hình | Cấu hình Feature Selection | Số features TB | Mean 5Y Macro-F1 | Pooled Macro-F1 | Worst-Year F1 | Accuracy TB | Fit TB/fold |
|---|---|---:|---:|---:|---:|---:|---:|
| **LightGBM** | `mrmr_K50` | 50,0 | **47,34%** | 52,11% | 40,99% | **63,29%** | 1,71s |
| **LightGBM** | `boruta_mrmr_K35` | 35,0 | **47,10%** | 51,49% | 39,89% | 61,55% | **1,34s** |
| **LightGBM** | **`nested_wf_auto` (Không rò rỉ K)** | 84,4 | 46,52% | **52,31%** | 41,66% | 62,12% | 4,23s |
| **LightGBM** | `boruta_mrmr_K50` | 50,0 | 45,47% | 49,05% | **42,85%** | 58,99% | 1,76s |
| **LightGBM** | `boruta_confirmed` (All-Relevant) | 222,2 | 44,01% | 47,70% | 35,01% | 57,21% | 8,44s |
| **LightGBM** | `baseline_257` | 257,0 | 43,15% | 46,52% | 33,44% | 56,86% | 8,14s |
| **XGBoost** | `mrmr_K50` | 50,0 | **47,68%** | 54,58% | **40,06%** | **62,53%** | 2,66s |
| **XGBoost** | `boruta_mrmr_K50` | 50,0 | 47,17% | **54,70%** | 39,23% | 61,96% | 2,15s |
| **XGBoost** | **`nested_wf_auto` (Không rò rỉ K)** | 119,4 | 46,98% | 54,02% | 39,11% | 62,20% | 4,94s |
| **XGBoost** | `baseline_257` | 257,0 | 46,93% | 52,39% | 37,38% | 59,76% | 12,09s |
| **XGBoost** | `boruta_confirmed` | 222,2 | 45,48% | 50,27% | 38,19% | 58,28% | 9,39s |
| **XGBoost** | `boruta_mrmr_K35` | 35,0 | 45,13% | 50,36% | 38,18% | 60,15% | **1,56s** |
| **Random Forest** | **`boruta_mrmr_K50`** | 50,0 | **40,53%** | **44,73%** | **35,90%** | 59,22% | **2,12s** |
| **Random Forest** | `mrmr_K50` | 50,0 | 40,03% | 44,63% | 30,43% | 60,69% | 2,29s |
| **Random Forest** | `boruta_confirmed` | 222,2 | 37,69% | 41,38% | 27,57% | **61,55%** | 3,31s |
| **Random Forest** | **`nested_wf_auto` (Không rò rỉ K)** | 119,4 | 36,98% | 41,23% | 32,92% | 59,14% | 2,87s |
| **Random Forest** | `baseline_257` | 257,0 | 35,27% | 38,44% | 24,83% | 60,71% | 3,03s |
| **Random Forest** | `boruta_mrmr_K35` | 35,0 | 30,02% | 32,21% | 24,18% | 54,17% | 1,85s |

#### c) Lựa chọn tự động trên tập kiểm định nội bộ (252 phiên Inner-Validation) của Nested Walk-Forward

| Năm Fold | LightGBM (Inner Choice / Inner F1) | XGBoost (Inner Choice / Inner F1) | Random Forest (Inner Choice / Inner F1) |
|---:|---|---|---|
| **2022** | `mi_K50` (51,55%) | `mi_K50` (48,72%) | `boruta_mrmr_K50` (47,08%) |
| **2023** | `boruta_confirmed` (49,66%) | `mrmr_K50` (58,74%) | `boruta_mrmr_K50` (29,27%) |
| **2024** | `mi_K50` (59,48%) | `mi_K50` (57,38%) | `boruta_confirmed` (47,55%) |
| **2025** | `boruta_mrmr_K50` (41,78%) | `boruta_confirmed` (39,92%) | `mrmr_K50` (46,07%) |
| **2026** | `boruta_mrmr_K50` (44,61%) | `boruta_confirmed` (56,83%) | `boruta_confirmed` (47,41%) |

**Phát hiện trọng tâm từ thực nghiệm Boruta + mRMR và Nested Walk-Forward:**
1. **Tại sao phải ghép đôi `Boruta + mRMR` thay vì chỉ dùng Boruta?** Boruta trả lời rất tốt câu hỏi *"đặc trưng nào có tín hiệu mạnh hơn biến giả"*, nên giữ tới **219–224 / 257 đặc trưng** (*All-Relevant*). Khi giữ cả ~222 biến có tương quan cao, LightGBM chỉ tăng nhẹ lên **44,01%** (so với 43,15% ở 257 biến) và XGBoost thậm chí giảm nhẹ xuống **45,48%**. Ngược lại, khi đưa tập `Confirmed` của Boruta qua bước **mRMR** để khử trùng lặp về **$K=35$–$50$**, LightGBM tăng lên **47,10%** ($K=35$) và nâng **Worst-Year F1 lên 42,85%** ($K=50$, tăng +9,41 điểm % so với 33,44% của bản 257 cột), XGBoost đạt Pooled F1 cao nhất **54,70%** ($K=50$), còn Random Forest tăng **+5,26 điểm % Mean F1** lên **40,53%** (và Worst-Year từ 24,83% lên **35,90%**).
2. **Xác nhận không có rò rỉ từ quá trình chọn $K$:** Ngay cả khi mô hình tự chọn mù hoàn toàn cấu hình `(selector, K)` trên 252 phiên inner-validation rồi mới đánh giá outer-test (`nested_wf_auto`), **cả 3 họ mô hình đều vượt `baseline_257` đồng thời trên Mean F1, Pooled F1 và Worst-Year F1** (LightGBM: **46,52% / 52,31% / 41,66%** vs 43,15% / 46,52% / 33,44%; XGBoost: **46,98% / 54,02% / 39,11%** vs 46,93% / 52,39% / 37,38%; Random Forest: **36,98% / 41,23% / 32,92%** vs 35,27% / 38,44% / 24,83%).

---

## 5. Xếp hạng tầm quan trọng đặc trưng cốt lõi từ trên xuống (Top 25 Master Ranking)

Đáp ứng yêu cầu giải trình định lượng xem đặc trưng nào đóng vai trò quyết định nhất khi dự báo xu hướng VN-Index, hệ thống tổng hợp điểm chuẩn hóa đồng thuận (*Consensus Composite Score*) từ **3 thước đo bổ trợ trên 5 fold Walk-Forward**: (1) độ ổn định và Z-score của **Boruta**, (2) thứ hạng không trùng lặp trung bình của **mRMR**, và (3) giá trị đóng góp biên phi tuyến **TreeSHAP**. Bảng dưới đây liệt kê **Top 25 đặc trưng xếp từ trên xuống** kèm ý nghĩa tài chính và chiều tác động ròng giữa chế độ Tăng (`Bull`) và Giảm (`Bear`):

![Bảng xếp hạng Top 25 đặc trưng quan trọng nhất từ trên xuống](assets/fig2_top25_ranked_importance.png)
*Hình 4. Xếp hạng Top 25 đặc trưng cốt lõi từ trên xuống theo điểm đồng thuận (Boruta + mRMR + TreeSHAP), chia rõ chiều tác động Bull (+) / Bear (-) lên xác suất xu hướng VN-Index.*

| Hạng | Tên biến (`feature`) | Ý nghĩa tài chính tiếng Việt | Boruta (Z TB) | mRMR Rank TB | TreeSHAP TB | Chiều tác động chính (Bull/Bear) |
|---:|---|---|---:|---:|---:|---|
| 1 | `shock_downside_hv60` | Biến động giảm giá 60 phiên (Downside HV60) | 5/5 (893,45) | 1,0 | 0,12014 | **Bear (-)** (`-0,51`) |
| 2 | `vn30_vol20` | Biến động rổ VN30 trong 20 phiên | 5/5 (1143,86) | 29,8 | 0,06187 | **Bull (+)** (`+0,48`) |
| 3 | `idx_vol20` | Biến động chỉ số VN-Index 20 phiên (HV20) | 5/5 (905,88) | 43,2 | 0,11093 | **Bull (+)** (`+0,24`) |
| 4 | `ext_vix_log_level` | Chỉ số sợ hãi thị trường Mỹ (Log VIX) | 5/5 (876,63) | 24,0 | 0,04914 | **Bear (-)** (`-0,42`) |
| 5 | `idx_vol60` | Biến động chỉ số VN-Index 60 phiên (HV60) | 5/5 (776,32) | 13,0 | 0,05632 | **Bear (-)** (`-0,56`) |
| 6 | `ext_us10y_level` | Lợi suất trái phiếu Chính phủ Mỹ 10 năm (US10Y) | 5/5 (613,59) | 13,8 | 0,06736 | **Bear (-)** (`-0,76`) |
| 7 | `idx_ma50_200` | Tín hiệu xu hướng dài hạn MA50 / MA200 | 5/5 (604,59) | 7,4 | 0,05284 | **Bear (-)** (`-0,06`) |
| 8 | `stocks_observed_count` | Số cổ phiếu HOSE hoạt động trong rổ | 5/5 (573,91) | 4,2 | 0,05375 | **Bull (+)** (`+0,73`) |
| 9 | `cs_put_through_share_ma20` | Tỷ trọng giao dịch thỏa thuận TB 20 phiên | 5/5 (402,96) | 14,4 | 0,08988 | **Bear (-)** (`-0,48`) |
| 10 | `ext_us3m_level` | Lợi suất tín phiếu Kho bạc Mỹ 3 tháng (US3M) | 5/5 (496,23) | 4,4 | 0,06290 | **Bear (-)** (`-0,69`) |
| 11 | `vn100_vol20` | Biến động rổ VN100 trong 20 phiên | 5/5 (753,72) | 62,8 | 0,03793 | **Bear (-)** (`-0,46`) |
| 12 | `ext_us_yield_curve_10y_3m` | Độ dốc đường cong lợi suất Mỹ (10Y - 3M) | 5/5 (568,55) | 8,4 | 0,04507 | **Bear (-)** (`-0,61`) |
| 13 | `ext_news_net_mean_ma20` | Điểm sắc thái tin tức TB 20 phiên | 5/5 (615,75) | 28,2 | 0,04501 | **Bear (-)** (`-0,50`) |
| 14 | `ext_news_bull_ratio_ma20` | Tỷ lệ tin tức tích cực TB 20 phiên | 5/5 (578,99) | 20,2 | 0,03233 | **Bear (-)** (`-0,34`) |
| 15 | `shock_volatility20_60` | Tỷ số biến động ngắn/dài (Vol20 / Vol60) | 5/5 (499,92) | 56,4 | 0,06314 | **Bull (+)** (`+0,67`) |
| 16 | `ext_dxy_ret60` | Xu hướng chỉ số đồng USD (DXY 60 phiên) | 5/5 (428,45) | 31,6 | 0,06459 | **Bear (-)** (`-0,71`) |
| 17 | `ext_shanghai_dist_ma50` | Xu hướng chứng khoán Trung Quốc (Shanghai vs MA50) | 5/5 (556,21) | 57,2 | 0,05245 | **Bull (+)** (`+0,64`) |
| 18 | `idx_atr14_pct` | Biên độ dao động thực ATR14 (% giá) | 5/5 (671,87) | 105,6 | 0,04513 | **Bull (+)** (`+0,70`) |
| 19 | `vn30_corr60` | Tương quan 60 phiên VN30 với VN-Index | 5/5 (429,95) | 15,2 | 0,04304 | **Bull (+)** (`+0,43`) |
| 20 | `shock_amihud_illiquidity20` | Chỉ số kém thanh khoản Amihud 20 phiên | 5/5 (512,47) | 23,0 | 0,02260 | **Bull (+)** (`+0,65`) |
| 21 | `stocks_return_count` | Số cổ phiếu có dữ liệu lợi suất hợp lệ | 5/5 (559,42) | 3,0 | 0,00244 | **Bull (+)** (`+0,14`) |
| 22 | `etf_corr30` | Tương quan 30p quỹ ETF E1VFVN30 với chỉ số | 5/5 (543,04) | 49,0 | 0,02508 | **Bull (+)** (`+0,44`) |
| 23 | `stocks_index_cap_coverage_lag1` | Độ bao phủ vốn hóa rổ VN-Index trễ 1p | 5/5 (461,82) | 11,6 | 0,02045 | **Bear (-)** (`-0,22`) |
| 24 | `ext_nikkei_dist_ma50` | Xu hướng chứng khoán Nhật (Nikkei vs MA50) | 5/5 (303,72) | 31,6 | 0,05140 | **Bull (+)** (`+0,70`) |
| 25 | `ext_gold_ret60` | Xu hướng giá Vàng thế giới 60 phiên | 5/5 (364,78) | 44,2 | 0,04513 | **Bear (-)** (`-0,25`) |

**Nhận xét cấu trúc Top 25 đặc trưng cốt lõi:**
1. **Nhóm Biến động & Cấu trúc rủi ro nội tại áp đảo ở tầng đỉnh (#1–#3, #5, #9, #15, #18–#20):** Đứng đầu tuyệt đối là `shock_downside_hv60` (Boruta 5/5 folds, Z=893,45; mRMR rank 1,0; SHAP=0,12014) cùng các chỉ báo độ bất ổn ngắn/trung hạn (`vn30_vol20`, `idx_vol20`, `idx_vol60`, `cs_put_through_share_ma20`). Trong cấu trúc thị trường Việt Nam, sự gia tăng của **biến động giảm dài hơn (HV60)** và **tỷ trọng giao dịch thỏa thuận (`cs_put_through_share_ma20`)** gắn mạnh với áp lực pha Bear, trong khi độ phủ thanh khoản rổ cổ phiếu HOSE (`stocks_observed_count`) đồng hành cùng pha Bull.
2. **Nhóm Vĩ mô & Liên thị trường quốc tế đóng vai trò trụ cột thứ hai (#4, #6, #10, #12, #16, #17, #24, #25):** Lợi suất trái phiếu Mỹ (`ext_us10y_level`, `ext_us3m_level`, đường cong lợi suất `ext_us_yield_curve_10y_3m`), sức mạnh đồng USD (`ext_dxy_ret60`) và chỉ số sợ hãi Mỹ (`ext_vix_log_level`) đều có điểm thuận chiều/nghịch chiều rất rõ ràng (khi US10Y, US3M hay DXY tăng cao, áp lực đẩy mô hình về pha **Bear (-)** tăng mạnh).
3. **Nhóm Sắc thái tin tức có mặt trực tiếp trong Top 15 (#13–#14):** Hai biến `ext_news_net_mean_ma20` và `ext_news_bull_ratio_ma20` đều được Boruta xác nhận 5/5 folds (Z lần lượt 615,75 và 578,99), là cầu nối tự nhiên dẫn sang bài toán phân rã chi tiết **chủ đề tin tức nào đang tác động trực tiếp vào từng đặc trưng cốt lõi trên**.

---

## 6. Kiểm chứng tích hợp Feature Selection vào hệ thống UltraEnsemble v2 / v3

### 6.1. Thiết lập tích hợp vào kiến trúc Ensemble

Trong kiến trúc **UltraEnsemble v3** (`ml/build_final_vnindex_champion.py`), tổ hợp `w_champ` gồm 9 luồng thành phần, trong đó 4 luồng sử dụng các tập đặc trưng rất rộng (`lgb_base_D5_curated` 233 cột chiếm 19,23%, `lgb_base_D4_omnibus` 243 cột chiếm 15,45%, `xgb_exp_D4_omnibus` 243 cột chiếm 11,16%, và `lgb_zreg_D6_ultra` 257 cột chiếm 2,01%) — **tổng cộng 47,85% trọng số**.

Để kiểm chứng xem Feature Selection có áp dụng được trực tiếp vào Ensemble không, thực nghiệm (`ml/experiment_ensemble_feature_selection.py`) giữ nguyên trọng số `w_champ` (không tinh chỉnh lại trên tập test để tránh thiên lệch chọn lựa) và kiểm tra bốn kịch bản:
- **Kịch bản A (Drop-in Replacement 47,85% trọng số):** Thay thế toàn bộ 4 luồng `D4/D5/D6` (233–257 cột) bằng phiên bản chạy trên đúng $K \in \{35, 50, 75, 100\}$ đặc trưng (`filter_mi` / `filter_mrmr`, fit độc lập trên từng fold).
- **Kịch bản B (Compact Replacement 55,57% trọng số):** Thay thêm cả nhánh `lgb_base_D3_shock_cross` (152 cột) bằng tập rút gọn $K$ đặc trưng.
- **Kịch bản D (`PureFS`):** Ensemble thuần túy chỉ huấn luyện trên đúng $K$ đặc trưng rút gọn kết hợp `analog_macro` (17 cột), loại bỏ hoàn toàn các nhánh `D1/D2/D3/D4/D5/D6` rộng.

### 6.2. Kết quả đối chiếu qua các tầng kiến trúc (2022–2026, 1.179 phiên)

| Cấu hình | Số features nhánh rộng | Raw Stack (Mean / Pooled) | v2 EMA-12 (Mean / Pooled) | v3 RawGated (Mean / Pooled) | v3 Gate+EMA (Mean / Pooled) | Worst-Year F1 (v3) |
|---|---|---:|---:|---:|---:|---:|
| **`Orig_257` (Gốc)** | 257 (`D6_ultra`) | 50,75% / 55,74% | **56,15%** / **62,72%** | 54,81% / 57,69% | 60,33% / 64,68% | 53,19% |
| **`A_filter_mrmr_K75`** | **75** (thay D4/D5/D6) | **53,03%** / **58,74%** | 54,61% / 62,58% | **58,07%** / **60,52%** | **60,85%** / **64,74%** | **55,09%** |
| **`B_filter_mrmr_K75`** | **75** (thay D3..D6) | 51,80% / 57,95% | 54,29% / 62,40% | 56,83% / 59,73% | **60,56%** / 64,16% | **54,28%** |
| **`A_filter_mrmr_K50`** | **50** (thay D4/D5/D6) | 51,38% / 57,36% | 54,46% / 61,33% | 55,50% / 59,02% | 59,15% / 63,27% | **53,46%** |
| **`B_filter_mrmr_K50`** | **50** (thay D3..D6) | 50,67% / 57,51% | 54,17% / 62,11% | 55,01% / 59,17% | 58,75% / 63,82% | **53,30%** |
| **`B_filter_mi_K50`** | **50** (thay D3..D6) | **52,48%** / **59,18%** | 53,63% / 60,92% | **56,54%** / **60,69%** | 57,95% / 62,75% | **53,30%** |
| **`D_PureFS_filter_mi_K50`** | Chỉ **50** (+17 analog) | 50,48% / 58,36% | 49,26% / 58,60% | 55,34% / 59,92% | 54,52% / 60,68% | 51,52% |

Chi tiết Macro-F1 (%) từng năm của các cấu hình Ensemble tiêu biểu (phiên bản hoàn chỉnh `v3 Gate+EMA`):

| Cấu hình | Năm 2022 | Năm 2023 | Năm 2024 | Năm 2025 | Năm 2026 | Mean 5Y | Pooled 5Y |
|---|---:|---:|---:|---:|---:|---:|---:|
| `Orig_257` (257 features) | 63,18% | **60,16%** | 53,19% | **62,78%** | 62,33% | 60,33% | 64,68% |
| **`A_filter_mrmr_K75`** | **64,84%** | 55,09% | **55,83%** | 62,07% | **66,41%** | **60,85%** | **64,74%** |
| **`B_filter_mrmr_K75`** | **65,22%** | 54,28% | **55,48%** | 61,32% | **66,47%** | **60,56%** | 64,16% |
| `A_filter_mrmr_K50` | 63,46% | 53,46% | 55,13% | 60,42% | 63,29% | 59,15% | 63,27% |

**Kết luận kiểm chứng trên Ensemble:**
1. **Cải thiện rõ rệt ở tầng dự báo thô (Raw Stack & RawGated — không phụ thuộc EMA):** Trước khi làm mượt EMA, `A_filter_mrmr_K75_Raw` đạt **53,03%** (+2,28 đ% so với `Orig_257_Raw` 50,75%) và `A_filter_mrmr_K75_v3_RawGated` nhảy vọt lên **58,07%** (**+3,27 điểm %** so với `Orig_257_v3_RawGated` 54,81%; Pooled tăng từ 57,69% lên **60,52%**). Ở ngưỡng $K=50$, `B_filter_mi_K50_Raw` cũng vượt bản gốc (+1,73 đ% Mean / +3,44 đ% Pooled). Điều này chứng minh việc rút gọn đặc trưng giúp cải thiện trực tiếp chất lượng tín hiệu gốc của các mô hình cây trong Ensemble chứ không phải do tham số làm mượt EMA.
2. **Đạt kỷ lục mới ở `UltraEnsemble v3` với ít hơn 70,8% số đặc trưng:** Khi dùng đầy đủ Gate + EMA-12 mà **không tinh chỉnh lại trọng số `w_champ`**, `A_filter_mrmr_K75` đạt **60,85% Mean 5Y Macro-F1** (+0,52 đ% so với 60,33% của bản 257 cột), **64,74% Pooled Macro-F1**, và đẩy năm yếu nhất (Worst-Year F1) từ **53,19%** lên **55,09%** (+1,90 đ%).
3. **Bảo toàn năng lực tại mốc cắt giảm 80,5% ($K=50$):** Kiểm định Paired Block-Bootstrap (2.000 lần lặp, block 20 phiên) cho thấy `A_filter_mrmr_K50` đạt **59,15%** Mean 5Y / **63,27%** Pooled / **53,46%** Worst-Year — chênh lệch với bản gốc 257 cột là **-1,18 đ%** (95% CI `[-4,81%, +2,16%]`, chứa 0, tức không có sự suy giảm có ý nghĩa thống kê dù bỏ 207/257 cột), đồng thời vẫn vượt trội baseline cũ `D2_lightgbm` tới **+13,02 điểm %** (95% CI `[+6,72%, +19,21%]`, khác biệt có ý nghĩa thống kê).

### 6.3. So sánh mô hình đơn lẻ All-in-One (`XGBoost 75`), bài học trọng số thời gian và `UltraEnsemble v4`

Nhằm trả lời hai câu hỏi thực tiễn: *(a) có thể gói gọn thành đúng 1 mô hình đơn lẻ đủ mạnh để triển khai nhẹ thay cho dàn nhiều nhánh hay không*, và *(b) liệu trọng số ưu tiên dữ liệu gần (`recency`), thuật toán `CatBoost` hoặc đưa thêm 30 biến chủ đề tin tức trực tiếp vào đầu vào huấn luyện có giúp phá mốc `60,85%` không*, nhóm thực hiện bổ sung hai thực nghiệm đối chứng nhân quả trên cùng 1.179 phiên (`ml/experiment_single_champion_and_v4.py` và `ml/experiment_single_and_v4_uniform.py`):

- **Phát hiện quan trọng về trọng số lệch thời gian (`recency half-life = 1.250`):** Khi áp dụng `recency weighting` và tinh chỉnh 96 tổ hợp ngưỡng trên 750 phiên Inner-OOF gần nhất (giai đoạn tăng trưởng 2019–2021), mô hình đánh mất ký ức về các nhịp sập Bear mạnh năm 2008 và 2011. Hệ quả là độ chính xác ngoài mẫu năm Bear 2022 tụt mạnh xuống còn `26%–37%`, kéo bản thử nghiệm `UltraEnsemble v4` có `recency` xuống `55,37%` (và `NestedAutoSingle` xuống `36,48%`). Ngược lại, khi quay về **trọng số Uniform cân bằng toàn lịch sử 2006–2026**, mọi cấu hình đều phục hồi rõ rệt:

| Nhóm / Cấu hình thử nghiệm | Kiến trúc & Số features | Mean 5Y F1 | Pooled F1 | Worst-Yr F1 | Kiểm chứng thống kê / Ghi chú |
|---|---|---:|---:|---:|---|
| **1 Model đơn (`XGBoost`, Raw)** | `d6_mi_K75` (Uniform) | **49,50%** | 57,05% | 39,19% | Thắng `LGBM 257 Raw` **`+5,79 đ%`** ($p<0{,}05$) |
| **1 Model đơn (`XGBoost`, Pure EMA-12)** | `d6_mrmr_K75` (không luật tay) | **51,60%** | **59,67%** | 41,03% | Accuracy **67,06%**; thắng `XGB 257` (**`+5,14 đ%`**) & `LGBM 257` (**`+7,89 đ%`**) |
| **1 Model đơn (`XGBoost`, Gate + EMA-12)** | **`d6_mrmr_K75`** (75 biến) | **56,76%** | 59,14% | **50,48%** | Vượt `D2_lightgbm` (`46,13%`) **`+10,63 đ%`** ($p<0{,}05$); năm 2026 đạt **68,2%** |
| **1 Model đơn (`LightGBM`, Gate + EMA-12)** | `d6_mi_K50` (50 biến) | 54,05% | 60,01% | 46,30% | Xếp #2 trong nhóm mô hình đơn |
| **1 Model đơn (`CatBoost`, Gate + EMA-12)** | `d6_mi_K75` (75 biến) | 49,55% | 50,73% | 36,45% | Kém `XGBoost` trên không gian bảng VN-Index |
| **`Compact_Eq3_d6_mrmr_K75` (`Gate+EMA`)** | 3 model `LGBM+XGB+CatBoost` (75 biến, bỏ 100% nhánh cũ) | **57,57%** | 59,45% | 49,74% | Cách `Orig_257 v3` `-2,77 đ%` (95% CI `[-8,43%, +0,84%]`, tương đương) |
| **`Standalone_Uniform_D6_50` (`Gate+EMA`)** | Thuần tự chạy (không file cache `.npz`) | 55,65% | 58,38% | 53,37% | Tự chủ hoàn toàn pipeline |
| **`v4_A_News_mRMR_K75_Exact` (`Gate+EMA`)** | Giữ `W_CHAMP` + 75 biến có chủ đề tin | 58,32% | 62,61% | **55,75%** | Đạt **Worst-Year F1 cao nhất** toàn nghiên cứu (`55,75%`) |
| **`v4_B_CatLGBXGB_D6_mRMR_K75`** | Thay 55,57% `D3..D6` bằng `LGBM+XGB+CatBoost` | **60,36%** | **64,51%** | 53,53% | **Accuracy cao nhất 71,27%**; năm 2022 đạt **67,0%** |
| **`A_filter_mrmr_K75` (Quán quân)** | Thay 47,85% `D4..D6` bằng `mRMR K=75` | **60,85%** | **64,74%** | **55,09%** | **Mean 5Y & Pooled F1 cao nhất toàn hệ thống** |

![So sánh mô hình đơn lẻ trọng số Uniform và UltraEnsemble v4](assets/fig7_single_uniform_and_v4.png)
*Hình 5. Kết quả thực nghiệm trọng số Uniform (2022–2026): (A) Tác động của mRMR, Pure EMA-12 và Gate trên từng model đơn; (B) Quỹ đạo từng năm giữa `XGBoost 75`, `Compact 3-model`, `A_filter_mRMR_K75` (`60,85%`) và `UltraEnsemble v4` (`60,36%`).*

Nhìn chung, `A_filter_mrmr_K75` (**60,85%**) giữ vững vị trí quán quân về cân bằng Mean/Pooled F1, `v4_B_CatLGBXGB_D6_mRMR_K75` (**60,36%**, Accuracy **71,27%**) là phương án thay thế diện rộng nhất (loại cả `D3..D6`), trong khi **`XGBoost (d6_mrmr_K75)`** (**51,60%** không luật tay / **56,76%** có Gate) là lựa chọn **1 mô hình đơn lẻ gọn nhẹ nhất**, vượt xa baseline đơn cũ (`43–46%`) từ `+5,14` đến `+10,63 điểm %`.

---

## 7. Đồ thị tác động Tin tức $\rightarrow$ Đặc trưng cốt lõi $\rightarrow$ Xu hướng VN-Index

Sau khi chọn và xếp hạng Top đặc trưng cốt lõi ở Mục 5, nghiên cứu trả lời câu hỏi tiếp theo từ hội đồng: **nhóm tin tức nào đang tác động thực sự đến các đặc trưng cốt lõi đó và qua đó chi phối chế độ VN-Index?** Hệ thống xây dựng đồ thị tác động có hướng 3 tầng (`ml/build_news_feature_impact_graph.py`, báo cáo đầy đủ tại `ml/reports/news_feature_impact_graph_20261119/REPORT.md`).

### 7.1. Kho dữ liệu 15.665 bài báo tài chính và quy tắc chống rò rỉ

- **Nguồn dữ liệu:** 15.665 bản tin thực tế thu thập từ kho lưu trữ VNDirect (`ml/data/external_2006_2026/vnd_news_archive.json.gz`, giai đoạn giao thoa 2020–2026 với dữ liệu đặc trưng), phân chia theo 5 chuyên mục gốc: `macro_news` (4.646 bài), `stock_news` (3.997 bài), `company_news` (2.822 bài), `analytic_report` (2.638 bài) và `daily_report` (1.562 bài).
- **Quy tắc dịch phiên chống rò rỉ tương lai ($\ge 15:00$):** Toàn bộ bài báo xuất bản từ $15:00$ trở đi (sau giờ đóng cửa HOSE) được tự động gán vào ngày giao dịch kế tiếp, bảo đảm tín hiệu tin tức phiên $t$ chỉ phản ánh thông tin đã có trước khi đóng cửa phiên $t$.
- **Phân loại 9 chủ đề tài chính & Sắc thái tiếng Việt:** Sử dụng bộ từ điển kinh tế – tài chính tiếng Việt kết hợp trọng số chuyên mục nguồn để ánh xạ từng bài báo vào 9 chủ đề kinh tế – thị trường và tính 2 tín hiệu chuẩn hóa hằng ngày cho mỗi chủ đề: *Cường độ chủ đề* (`topic_intensity`) và *Áp lực tin tiêu cực* (`neg_news_pressure`).

| Mã chủ đề | Tên chủ đề tin tức | Số bài | Số phiên có tin | Sắc thái TB | Số cạnh ý nghĩa ($p<0{,}05$) |
|---|---|---:|---:|---:|---:|
| `T1_FED_US_RATES` | Lãi suất FED & Trái phiếu Mỹ | 274 | 224 | -0,02 | 4 |
| `T2_FX_SBV_POLICY` | Tỷ giá USD/VND & Chính sách NHNN | 315 | 291 | +0,08 | 4 |
| `T3_BANKING_CREDIT` | Ngân hàng & Tăng trưởng Tín dụng | 2.720 | 1.010 | +0,33 | 7 |
| `T4_REALESTATE_BOND` | Bất động sản & Trái phiếu DN | 1.907 | 757 | +0,28 | 3 |
| `T5_FOREIGN_LIQUIDITY` | Khối ngoại, ETF & Thanh khoản | 1.347 | 584 | +0,08 | 4 |
| `T6_GLOBAL_GEO_COMMOD` | TT Quốc tế, VIX & Hàng hóa (Vàng/Dầu) | 1.115 | 524 | +0,15 | 7 |
| `T7_EARNINGS_VALUATION` | KQKD Doanh nghiệp & Định giá P/E | 2.618 | 1.013 | +1,57 | **9** |
| `T8_BROKERS_BLUECHIP` | Công ty Chứng khoán & Nhóm Bluechip | 2.663 | 921 | +0,37 | 0 |
| `T9_MARKET_SHOCK_SENTIMENT` | Biến động Mạnh, Giải chấp & Tâm lý | 1.291 | 525 | +0,40 | 3 |

### 7.2. Cấu trúc đồ thị 3 tầng và các cạnh tác động có ý nghĩa thống kê

Bằng kiểm định phối hợp Event Study ($\Delta_5 Z$), nhân quả Granger đa trễ $L \in \{1, 3, 5\}$ [FS8] và tương quan Spearman, đồ thị phát hiện tổng cộng **41 liên kết `Chủ đề Tin tức -> Đặc trưng cốt lõi` đạt ý nghĩa thống kê** ($p_{\min} < 0{,}05$ và $|\Delta_5 Z| \ge 0{,}10\sigma$; hiển thị Top 23 cạnh mạnh nhất trên đồ thị).

![Đồ thị tác động 3 tầng Tin tức - Đặc trưng cốt lõi - Xu hướng VN-Index](assets/fig5_news_feature_impact_graph.png)
*Hình 5. Đồ thị mạng 3 tầng `Chủ đề Tin tức (trái) -> Đặc trưng cốt lõi Top 25 (giữa) -> Xu hướng VN-Index Bull/Bear (phải)`, trong đó nét liền là đường dẫn có $p < 0{,}01$ và độ dày tỷ lệ với cường độ phản ứng $\Delta_5 Z$.*
*Hình 6. Đồ thị mạng 3 tầng `Chủ đề Tin tức (trái) -> Đặc trưng cốt lõi Top 25 (giữa) -> Xu hướng VN-Index Bull/Bear (phải)`, trong đó nét liền là đường dẫn có $p < 0{,}01$ và độ dày tỷ lệ với cường độ phản ứng $\Delta_5 Z$.*

![Heatmap phản ứng Event Study và nhân quả Granger](assets/fig6_news_event_heatmap.png)
*Hình 6. Bản đồ nhiệt phản ứng chuẩn hóa Event Study $\Delta_5 Z$ qua 5 phiên sau cú sốc tin tức (dấu `*`: $p<0{,}05$; dấu `**`: $p<0{,}01$; dấu `G`: Granger Causality $p<0{,}05$).*
*Hình 7. Bản đồ nhiệt phản ứng chuẩn hóa Event Study $\Delta_5 Z$ qua 5 phiên sau cú sốc tin tức (dấu `*`: $p<0{,}05$; dấu `**`: $p<0{,}01$; dấu `G`: Granger Causality $p<0{,}05$).*

Bảng tổng hợp các cạnh truyền dẫn tiêu biểu nhất (trích từ `news_feature_edges.csv`):

| Chủ đề Tin tức | Chế độ tín hiệu | Đặc trưng cốt lõi đích | Số sự kiện | $\Delta_5 Z$ ($\sigma$) | Kiểm định thống kê nổi bật |
|---|---|---|---:|---:|---|
| **Bất động sản & Trái phiếu DN** | Cường độ (`topic_intensity`) | `idx_ma50_200` (Xu hướng dài hạn) | 258 | **$+0{,}28\sigma$** | $p_{\text{event}}=1{,}67{\times}10^{-6}$, Granger $F=3{,}12$ ($L=5, p=0{,}0082$) |
| **TT Quốc tế, VIX & Hàng hóa** | Tin tiêu cực (`neg_news_pressure`) | `ext_us10y_level` (Lợi suất US10Y) | 125 | **$-0{,}27\sigma$** | $p_{\text{event}}=0{,}0051$, Spearman $p=0{,}0194$ |
| **Biến động Mạnh, Giải chấp** | Tin tiêu cực (`neg_news_pressure`) | `cs_put_through_share_ma20` (Thỏa thuận) | 116 | **$+0{,}26\sigma$** | Spearman $r=+0{,}077$ ($p=0{,}0016$), $p_{\text{event}}=0{,}0582$ |
| **Lãi suất FED & Trái phiếu Mỹ** | Cường độ (`topic_intensity`) | `cs_put_through_share_ma20` (Thỏa thuận) | 164 | **$+0{,}24\sigma$** | $p_{\text{event}}=0{,}0054$, Spearman $p=0{,}0011$ |
| **Tỷ giá USD/VND & NHNN** | Cường độ (`topic_intensity`) | `ext_nikkei_dist_ma50` (Nhật vs MA50) | 195 | **$-0{,}23\sigma$** | $p_{\text{event}}=0{,}0033$, Spearman $p=0{,}0335$ |
| **Tỷ giá USD/VND & NHNN** | Cường độ (`topic_intensity`) | `idx_ma50_200` (Xu hướng dài hạn) | 195 | **$+0{,}22\sigma$** | $p_{\text{event}}=0{,}0026$ |
| **Khối ngoại, ETF & Thanh khoản** | Tin tiêu cực (`neg_news_pressure`) | `cs_put_through_share_ma20` (Thỏa thuận) | 150 | **$+0{,}22\sigma$** | $p_{\text{event}}=0{,}0252$, Spearman $p=0{,}0096$ |
| **Biến động Mạnh, Giải chấp** | Cường độ (`topic_intensity`) | `ext_us10y_level` (Lợi suất US10Y) | 253 | **$-0{,}20\sigma$** | $p_{\text{event}}=0{,}0025$, Granger $F=9{,}95$ ($L=1, p=0{,}0016$) |
| **Ngân hàng & Tín dụng** | Tin tiêu cực (`neg_news_pressure`) | `ext_gold_ret60` (Giá Vàng 60p) | 168 | **$-0{,}20\sigma$** | $p_{\text{event}}=0{,}0356$ |
| **Lãi suất FED & Trái phiếu Mỹ** | Tin tiêu cực (`neg_news_pressure`) | `ext_us10y_level` (Lợi suất US10Y) | 85 | $-0{,}16\sigma$ | Granger $F=7{,}83$ ($L=1, p=0{,}0052$) |
| **Lãi suất FED & Trái phiếu Mỹ** | Cường độ (`topic_intensity`) | `ext_news_net_mean_ma20` (Sắc thái 20p) | 164 | $-0{,}15\sigma$ | Granger $F=7{,}20$ ($L=1, p=0{,}0074$) |
| **TT Quốc tế, VIX & Hàng hóa** | Cường độ (`topic_intensity`) | `stocks_observed_count` (Độ rộng HOSE) | 232 | $-0{,}11\sigma$ | Granger $F=\mathbf{14{,}91}$ ($L=1, p=0{,}0001$) |
| **Tỷ giá USD/VND & NHNN** | Tin tiêu cực (`neg_news_pressure`) | `ext_news_net_mean_ma20` (Sắc thái 20p) | 76 | $-0{,}10\sigma$ | Granger $F=5{,}73$ ($L=3, p=0{,}0007$) |
| **KQKD Doanh nghiệp & P/E** | Cường độ (`topic_intensity`) | `idx_atr14_pct` & `idx_vol20` | 269 | $-0{,}15\sigma / -0{,}14\sigma$ | $p_{\text{event}}=0{,}017 / 0{,}021$, Granger $p<0{,}036$ |

**Diễn giải cơ chế lan truyền kinh tế trên thị trường chứng khoán Việt Nam:**
1. **Cơ chế giao dịch thỏa thuận như "van hấp thụ áp lực" (FED, Khối ngoại & Giải chấp $\rightarrow$ `cs_put_through_share_ma20` $\rightarrow$ Bear):** Khi áp lực tin tức từ khối ngoại rút ròng/ETF (`T5`), tin tức giải chấp mạnh (`T9`) hoặc nhịp tin FED (`T1`) tăng vọt, tỷ trọng giao dịch thỏa thuận 20 phiên (`cs_put_through_share_ma20` — Top 9 SHAP) tăng thêm $+0{,}22\sigma$ đến $+0{,}26\sigma$ trong 5 phiên kế tiếp, phản ánh dòng vốn tổ chức cơ cấu/sang tay ngoài bảng điện trước khi đẩy xác suất thị trường nghiêng về **Bear (-)**.
2. **Truyền dẫn nhân quả Granger từ Tin vĩ mô sang Sắc thái thị trường & Độ rộng rổ HOSE:** Các cú sốc tin tỷ giá/NHNN (`T2`, Granger $F=5{,}73, p=0{,}0007$) và lãi suất FED (`T1`, Granger $F=7{,}20, p=0{,}0074$) đi trước sự suy giảm của điểm sắc thái tin tức chung `ext_news_net_mean_ma20` (#13); trong khi biến động VIX/hàng hóa toàn cầu (`T6`) gây nhân quả mạnh lên số cổ phiếu hoạt động trên HOSE `stocks_observed_count` (`Granger F = 14,91, p = 0,0001`). Ngược lại, mùa công bố KQKD & định giá (`T7`) làm hạ nhiệt biến động ngắn hạn `idx_atr14_pct` và `idx_vol20` ($\Delta_5 Z = -0{,}14\sigma$ đến $-0{,}15\sigma$).
3. **Lưu ý cách đọc dấu phản ứng hồi quy trung bình ($\Delta_5 Z$):** Các cú sốc tin tức tiêu cực thường xuất hiện ngay tại đỉnh căng thẳng (ví dụ US10Y hay biến động Downside HV60 đã dâng cao vào ngày $t$), nên biến thiên $\Delta_5 Z = Z_{t+5} - Z_t$ âm phản ánh nhịp giải tỏa/hồi quy một phần sau sự kiện, bổ trợ chứ không thay thế hướng tĩnh TreeSHAP của đặc trưng ở tầng 2. Đồ thị tương tác HTML trực quan (cho phép lọc theo chủ đề, phóng to/di chuột xem từng cạnh) được lưu tại `ml/reports/news_feature_impact_graph_20261119/news_impact_graph_interactive.html`.

---

## 8. Tài liệu tham khảo chuyên đề Feature Selection

- **[FS1]** Guyon, I., & Elisseeff, A. (2003). An Introduction to Variable and Feature Selection. *Journal of Machine Learning Research (JMLR)*, 3, 1157–1182. DOI: `10.1162/153244303322753616`.
- **[FS2]** Peng, H., Long, F., & Ding, C. (2005). Feature Selection Based on Mutual Information: Criteria of Max-Dependency, Max-Relevance, and Min-Redundancy. *IEEE Transactions on Pattern Analysis and Machine Intelligence (TPAMI)*, 27(8), 1226–1238. DOI: `10.1109/TPAMI.2005.159`.
- **[FS3]** Kursa, M. B., & Rudnicki, W. R. (2010). Feature Selection with the Boruta Package. *Journal of Statistical Software*, 36(11), 1–13. DOI: `10.18637/jss.v036.i11`.
- **[FS4]** Chandrashekar, G., & Sahin, F. (2014). A Survey on Feature Selection Methods. *Computers & Electrical Engineering*, 40(1), 16–28. DOI: `10.1016/j.compeleceng.2013.11.024`.
- **[FS5]** Li, J., Cheng, K., Wang, S., Morstatter, F., Trevino, R. P., Tang, J., & Liu, H. (2017). Feature Selection: A Data Perspective. *ACM Computing Surveys (CSUR)*, 50(6), Article 94, 94:1–94:45. DOI: `10.1145/3136625`.
- **[FS6]** Lundberg, S. M., & Lee, S.-I. (2017). A Unified Approach to Interpreting Model Predictions. *Advances in Neural Information Processing Systems 30 (NIPS 2017)*, 4765–4774.
- **[FS7]** Htun, H. H., Biehl, M., & Petkov, N. (2023). Survey of Feature Selection and Extraction Techniques for Stock Market Prediction. *Financial Innovation*, 9(1), 26. DOI: `10.1186/s40854-022-00441-7`.
- **[FS8]** Granger, C. W. J. (1969). Investigating Causal Relations by Econometric Models and Cross-spectral Methods. *Econometrica*, 37(3), 424–438. DOI: `10.2307/1912791`.
