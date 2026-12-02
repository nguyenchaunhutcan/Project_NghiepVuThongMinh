# Kết quả cải thiện phân loại xu hướng từng mã — 26/10/2026

## Kết luận

Đã chạy xong 12 pipeline. Bản được khóa từ validation là `B1_base_classifier_adjusted`. Macro-F1 validation **0.3938**, nhưng evaluation chỉ **0.3311**, thấp hơn RF nền **0.3603** và quy tắc momentum **0.3633**. **Không đạt cả bốn điều kiện chất lượng; không triển khai.** Tăng điểm validation chưa chuyển thành khả năng khái quát hóa.

## Đã thử gì và vì sao

RF cũ dùng cân bằng lớp có thể báo tăng/giảm quá nhiều. Vòng này thử nhân điểm từng lớp bằng trọng số học từ dự báo ngoài mẫu quá khứ; đồng thời thử LightGBM phân cấp (có biến động rồi mới xét hướng), LightGBM ordinal (thứ tự giảm/đi ngang/tăng), CatBoost dùng chung và CatBoost có nhận dạng mã one-hot. Cặp CatBoost giữ cùng tham số để xét riêng tác dụng nhận dạng mã.

Giữ nguyên 71 feature, ngưỡng nhãn và mẫu của vòng regime trước: 59.425 dòng, 30 mã; train cửa sổ ba năm, cập nhật mỗi quý. Tái sử dụng dự báo RF B1/B2 đã khóa hash; bốn họ mới được train thật. Mỗi họ có bản raw và adjusted. Evaluation có **21,450 mẫu**, ngày phát dự báo **2023-08-21 → 2026-09-25**.

Điều chỉnh điểm chỉ dùng một năm dự báo OOS có `date < boundary` và `label_end < boundary`; tối thiểu 500 mẫu và 30 mẫu mỗi lớp. Tìm 18 bộ trọng số, phạt mức điều chỉnh lớn, chỉ nhận nếu macro-F1 quá khứ tăng ít nhất 0,005. Khóa trọng số cả quý. Đây **không phải hiệu chuẩn xác suất**. Trong evaluation, quy tắc có thể học từ nhãn của quý trước sau khi nhãn đủ 20 phiên; đây là đánh giá thích nghi theo thời gian, không phải một mô hình đóng băng suốt bốn năm.

## Toàn bộ kết quả cùng tập mẫu

| Pipeline | F1 validation | F1 evaluation | Balanced accuracy evaluation | Accuracy evaluation |
| --- | --- | --- | --- | --- |
| B1_base_classifier_raw | 0.3523 | 0.3603 | 39.05% | 44.00% |
| B1_base_classifier_adjusted | 0.3938 | 0.3311 | 33.17% | 49.79% |
| B2_regime_classifier_raw | 0.3643 | 0.3478 | 37.07% | 43.62% |
| B2_regime_classifier_adjusted | 0.3567 | 0.3328 | 33.51% | 48.44% |
| hierarchical_lgbm_raw | 0.3314 | 0.2924 | 33.23% | 65.17% |
| hierarchical_lgbm_adjusted | 0.3549 | 0.3146 | 32.97% | 59.57% |
| ordinal_lgbm_raw | 0.3391 | 0.2828 | 32.64% | 64.61% |
| ordinal_lgbm_adjusted | 0.3822 | 0.2978 | 32.14% | 59.84% |
| catboost_shared_raw | 0.3198 | 0.2795 | 33.09% | 66.23% |
| catboost_shared_adjusted | 0.3802 | 0.2929 | 30.87% | 58.04% |
| catboost_asset_raw | 0.3126 | 0.2763 | 32.75% | 65.86% |
| catboost_asset_adjusted | 0.3721 | 0.2978 | 31.36% | 58.41% |

| Đối chứng | F1 evaluation | Accuracy |
| --- | --- | --- |
| B0_global | 0.2695 | 67.84% |
| B0_ticker | 0.2695 | 67.84% |
| B0_momentum | 0.3633 | 55.02% |

Bản được chọn bắt đúng giảm/đi ngang/tăng lần lượt: 17.14%, 65.29%, 17.08%. Điều chỉnh tăng accuracy nhưng làm mất khả năng bắt hai lớp tăng/giảm; không thể lấy accuracy cao hơn làm bằng chứng model tốt hơn.

| Năm | Số mẫu | F1 bản đã chọn | F1 RF raw |
| --- | --- | --- | --- |
| 2023 | 2604 | 0.2795 | 0.2826 |
| 2024 | 6955 | 0.3005 | 0.2268 |
| 2025 | 6780 | 0.2977 | 0.4671 |
| 2026 | 5111 | 0.3876 | 0.3921 |

| Khối bootstrap | CI95% chênh F1 so RF raw |
| --- | --- |
| 20 | [-0.07988, 0.0107] |
| 60 | [-0.08643, 0.02138] |

Cả hai khoảng đều đi qua 0; chưa có bằng chứng cải thiện.

| Điều kiện | Kết quả |
| --- | --- |
| f1_over_best_simple_baseline_by001 | Không đạt |
| both_paired_ci_lower_positive | Không đạt |
| each_recall_at_least025 | Không đạt |
| wins_at_least3_years | Không đạt |

### Giới hạn bắt buộc đọc

- Đây là kiểm tra **hồi cứu**, không phải kiểm định mù: các năm 2023–2026 đã được xem trong những vòng trước. Không chọn lại model vì thấy điểm evaluation đẹp hơn.
- Dùng 30 mã thuộc rổ hiện tại nên có thiên lệch sống sót; không tái tạo thành phần VN30 từng thời điểm.
- OHLCV nguồn DNSE chưa xác minh đầy đủ cơ sở điều chỉnh chia tách/cổ tức. Lịch sử chỉ số VN-Index từ 2006 không đồng nghĩa mỗi cổ phiếu có OHLCV từ 2006. Không bù dữ liệu trước IPO.
- Việc loại đường giá tương lai không hợp lệ giúp tạo nhãn sạch nhưng có thể làm lệch tập đánh giá vì tại ngày dự báo chưa biết mẫu nào sẽ bị loại. Khoảng thiếu dữ liệu làm evaluation thực tế không phủ đủ mọi ngày từ đầu 2023.
- Chưa có lịch sử lãi suất tiền gửi và báo cáo tài chính đúng thời điểm công bố đủ tin cậy trong vòng này. Không tạo dữ liệu giả để thêm feature.
- Các nhãn 20 phiên chồng lấn. Bootstrap theo khối ngày 20/60 phiên, giữ các mã cùng ngày cùng khối, giúp xét phụ thuộc nhưng không xóa các thiên lệch trên.
- Chưa đo hiệu quả sau phí, thanh khoản, quay vòng hay giao dịch thật. Chưa đủ căn cứ đưa lên web.

### Đọc metric

**Macro-F1** (0–1): trung bình F1 riêng của giảm/đi ngang/tăng, các lớp có trọng số ngang nhau. Cao hơn tốt hơn; không phải xác suất tăng hay lợi nhuận. **Balanced accuracy**: trung bình tỷ lệ bắt đúng từng lớp. Với ba lớp, đoán hằng một lớp cho mức 1/3; với hai hướng là 1/2. **Recall**: trong các trường hợp thực sự thuộc một lớp, bắt đúng bao nhiêu. **Accuracy**: tỷ lệ đúng toàn bộ mẫu, dễ bị lớp đi ngang đông áp đảo. **CI95%**: khoảng bất định ước lượng bằng bootstrap, không phải cam kết 95% dự báo đúng.

### Mã nguồn và kiểm tra

- [Huấn luyện](../ml/train_stock_regime_adaptive.py), [quy tắc quyết định](../ml/stock_regime_adaptive_decisions.py), [4 kiểm thử](../ml/test_stock_regime_adaptive.py): đã pass; smoke fit cả bốn họ mới đã pass.
- Đã xác minh 60 checksum artifact, hash mã nguồn đăng ký trước chạy, cùng cohort giữa 12 pipeline và ranh giới nhãn quá khứ trong audit. **42 file bảo vệ model thị trường/optimizer giữ nguyên hash**.
- [Report JSON đầy đủ theo năm và từng mã](../ml/reports/stock_regime_adaptive_20261026/report.json), [protocol](../ml/reports/stock_regime_adaptive_20261026/protocol.json), [coverage](../ml/reports/stock_regime_adaptive_20261026/coverage.csv).
- Không sửa model VN-Index, không xuất ONNX hay thay model web.

Hướng tiếp theo có cơ sở: ưu tiên kiểm tra điều chỉnh giá/corporate action, bổ sung dữ liệu có thời điểm công bố và thu dự báo tương lai đủ nhãn. Không tiếp tục chọn kiến trúc theo cùng tập evaluation rồi gọi đó là kết quả kiểm định độc lập.
