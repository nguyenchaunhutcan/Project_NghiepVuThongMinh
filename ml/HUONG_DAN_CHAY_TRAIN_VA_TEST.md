# Chạy train/test và tìm đúng file mô hình VN-Index

> Cập nhật T60/T120 ngày 11/11/2026: script riêng là [train_vnindex_long_horizons.py](train_vnindex_long_horizons.py), báo cáo ở [multihorizon_ensemble_20261111](reports/multihorizon_ensemble_20261111/REPORT.md), hướng dẫn server ở [README của gói đa kỳ hạn](deployment/vnindex_multihorizon_20261111/README.md). Các kết quả model đơn bên dưới vẫn là **T20**, không phải kết quả T60/T120.

> Bản cải thiện T60/T120 mới, vẫn giữ nguyên model T20: [bảng kết quả](BANG_T20_T60_T120_CAI_THIEN.md), [báo cáo và tham số](reports/long_horizon_robust_20261111/REPORT.md), [gói server riêng](deployment/vnindex_multihorizon_robust_20261111/README.md). Lần chọn tổ hợp v2 không ổn định được giữ trong báo cáo; bản gộp sáu họ là bản đang đề xuất tích hợp thử.

## 1. Script model đơn lẻ mới

[train_vnindex_single_models_full.py](train_vnindex_single_models_full.py) chạy sáu model: XGBoost, Decision Tree, LightGBM, Random Forest, Logistic Regression và MLP trên các danh sách cột D0–D6 đã lưu.

Lệnh đã dùng cho báo cáo ngày 10/11/2026, chạy từ PowerShell bằng môi trường Python trong WSL hiện có:

```powershell
wsl -e env CUBLAS_WORKSPACE_CONFIG=:4096:8 PYTHONWARNINGS=once python3 -u /mnt/d/Project_CT250H_NienLuanChuyenNganh/ml/train_vnindex_single_models_full.py --out /mnt/d/Project_CT250H_NienLuanChuyenNganh/ml/reports/single_models_full_20261110_verified
```

Máy khác cần đổi đường dẫn và có các thư viện Python phù hợp. MLP dùng CUDA nếu có, ngược lại CPU. Biến CUBLAS_WORKSPACE_CONFIG hỗ trợ tính tái lập các phép tính CUDA. Lệnh này không ghi đè model production.

Script có kiểm tra hash khi tiếp tục một thư mục kết quả. Không trộn các lượt có code hoặc dữ liệu khác nhau vào cùng một báo cáo. Các fold đã có metrics được bỏ qua khi chạy tiếp; phần refit cuối được chạy lại.

## 2. “Train đủ dữ liệu” và “test” trong lần chạy này

- Mỗi fold lấy toàn bộ lịch sử từ 2006 đủ điều kiện: nhãn không thiếu, kết thúc nhãn trước biên test, qua điều kiện khởi động chỉ báo.
- Năm test 2022/2023/2024/2025/2026 lần lượt dùng 3.909/4.158/4.407/4.657/4.906 mẫu Train và 249/249/250/249/182 mẫu test.
- Tổng 1.179 ngày test khác nhau. Một ngày được chấm bởi nhiều model nhưng không trở thành nhiều quan sát thị trường độc lập.
- 6 model × 7 bộ × 5 fold = **210 lượt đánh giá**; mỗi lượt có seed 42.
- Sau khi đánh giá, train lại **42 model cuối** trên 5.108 mẫu đã trưởng thành tính đến 28/10/2026. Không lấy điểm ngay trên những mẫu đã học này làm điểm ngoài mẫu.
- Không có EMA, gate R1–R3 hoặc trộn model trong điểm classifier đơn của báo cáo mới.

Các model cũ D0–D2 đã dùng đủ lịch sử trưởng thành ở mỗi fold. Phần bổ sung của lần chạy mới là kiểm tra D3–D6 cùng sáu model, với cấu hình cố định và epoch MLP được chọn lại trong Train. Không coi việc đổi cấu hình là chỉ đơn thuần thêm dòng dữ liệu.

## 3. Epoch và tham số được ghi ở đâu?

Chỉ MLP có epoch. Tối đa 200 epoch thăm dò, dừng sớm sau 20 epoch không tăng Macro-F1 trên validation thuộc Train. Validation lấy phần thời gian cuối của Train, tối đa 252 mẫu; phần inner Train được purge nhãn chạm validation. Tiền xử lý inner fit riêng trên inner Train.

Sau khi chọn epoch, MLP được khởi tạo lại và train trên toàn bộ outer Train đúng số epoch đó rồi mới chấm test. Chọn 5 epoch sau 25 epoch thăm dò không có nghĩa chỉ dùng một phần dữ liệu Train.

XGBoost/LightGBM ghi số vòng boosting thực chạy; Random Forest ghi số cây; Logistic Regression ghi số vòng solver; Decision Tree là một cây. Không gọi các số này là epoch.

Trong [thư mục kết quả được xác minh](reports/single_models_full_20261110_verified/):

| File | Nội dung |
|---|---|
| [REPORT.md](reports/single_models_full_20261110_verified/REPORT.md) | Cách test, bảng Mean Macro-F1 D0–D6, từng fold, tham số và epoch |
| [summary_with_pooled.csv](reports/single_models_full_20261110_verified/summary_with_pooled.csv) | Điểm trung bình theo năm và điểm gộp, 42 cặp model/bộ |
| [metrics_all_folds.csv](reports/single_models_full_20261110_verified/metrics_all_folds.csv) | 210 lượt, số mẫu, mốc train/test, epoch hoặc vòng học |
| [MLP_epochs_thuc_te.csv](reports/single_models_full_20261110_verified/MLP_epochs_thuc_te.csv) | Số epoch được chọn và số epoch thăm dò của 35 lượt MLP |
| [all_actual_parameters.json](reports/single_models_full_20261110_verified/all_actual_parameters.json) | Tham số thực tế của model, gồm cả mặc định thư viện |
| [all_actual_parameters.csv](reports/single_models_full_20261110_verified/all_actual_parameters.csv) | Tham số dạng bảng để mở bằng Excel |
| [run_manifest.json](reports/single_models_full_20261110_verified/run_manifest.json) | Hash dữ liệu/code, phiên bản thư viện, cấu hình |
| [launch.json](reports/single_models_full_20261110_verified/launch.json) | Lệnh chạy và môi trường CUDA |
| [input_audit.json](reports/single_models_full_20261110_verified/input_audit.json) | Đối chiếu dữ liệu cũ/mới và GPU sử dụng |
| [verification.json](reports/single_models_full_20261110_verified/verification.json) | Kiểm tra số lượt, tính lại Macro-F1, thời gian nhãn, reload model cuối |

Mỗi thư mục `runs/<bộ>/<năm>/<model>/` lưu `model.joblib`, `parameters.json`, `metrics.json`, `predictions.csv`, classification report và confusion matrix. MLP có thêm hai file đường học `epoch_selection.csv`, `refit_training.csv`.

Mỗi thư mục `final_refits/<bộ>/<model>/` chứa model cuối và receipt với số mẫu đủ nhãn đã học. Điểm báo cáo vẫn là điểm test của các fold, không phải điểm refit.

## 4. File train model đơn cũ ở đâu?

Bản nguồn được lưu cùng thí nghiệm gốc tại:

[source_snapshot.py](reports/team_trend_all_history_20261106/source_snapshot.py)

Đợt đó chạy 14 cấu hình model/baseline trên D0–D2, tìm cấu hình bằng inner folds và có nhiều seed cho một số model. Xem [báo cáo model đơn cũ](reports/single_models_20261110/BAO_CAO_MODELS_DON_LE.md). Không trộn các số của đợt cũ với cấu hình mới mà thiếu chú thích.

## 5. File train/tạo tổ hợp F1 6x ở đâu?

| File | Vai trò |
|---|---|
| [build_vnindex_super_dataset.py](build_vnindex_super_dataset.py) | Xây dữ liệu đặc trưng, nối nguồn và tạo nhãn |
| [train_vnindex_super_ensemble.py](train_vnindex_super_ensemble.py) | Huấn luyện/tạo các luồng model thành phần D0–D5 |
| [train_vnindex_ultra_v2.py](train_vnindex_ultra_v2.py) | Bổ sung D6, hồi quy lợi suất chuẩn hóa và các luồng cập nhật |
| [build_final_vnindex_champion.py](build_final_vnindex_champion.py) | Đọc các luồng đã có, kết hợp theo trọng số, EMA và gate; tạo báo cáo benchmark v3 |
| [export_vnindex_ultra_v3_onnx.py](export_vnindex_ultra_v3_onnx.py) | Refit/đóng gói triển khai ONNX, có thay đổi một nhánh và bước chuyển điểm |

**60,33% Mean Macro-F1 và 64,68% Pooled Macro-F1 là điểm của toàn tổ hợp benchmark đã lưu**, không phải điểm LightGBM đơn. Chỉ chạy file champion không có nghĩa tự thu thập dữ liệu và train lại mọi model từ đầu; nó cần các kết quả trung gian theo code.

Bản ONNX thay XGBoost D4 bằng một LightGBM và dùng bước xấp xỉ khác; PASS suy luận không tự chứng minh giữ nguyên điểm benchmark. Model triển khai hiện tại không bị thay bằng các model đơn mới trong lần chạy này.
