# T20 giữ nguyên, T60/T120 cải thiện

| Kỳ hạn | Mean Macro-F1 | Pooled Macro-F1 | Ghi chú |
|---|---:|---:|---|
| T20 benchmark lịch sử | 60,33% | 64,68% | Model cũ giữ nguyên; chưa xác nhận lại điểm cho đúng graph ONNX |
| T60 gộp sáu họ | 33.98% | 37.74% | Tăng từ 30.38% Mean / 32.55% pooled |
| T120 gộp sáu họ | 29.57% | 30.83% | Tăng từ 19.32% Mean / 22.12% pooled |

Các điểm T60/T120 là kết quả phát triển hồi cứu trên cùng ngày và nhãn với bản đầu, chưa phải kiểm chứng tiến cứu độc lập. T20 khác cấu hình và tập ngày nên không dùng bảng để tách riêng tác động của kỳ hạn.

[Báo cáo đầy đủ, gồm cả lần thử không cải thiện](reports/long_horizon_robust_20261111/REPORT.md).

[Gói ZIP riêng chứa ba ONNX và hướng dẫn](deployment/vnindex_multihorizon_robust_20261111.zip).

[Hướng dẫn server](deployment/vnindex_multihorizon_robust_20261111/README.md).
